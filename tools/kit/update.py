"""Move a project to this kit's version, or undo the last update. Run in the project's root, from the
downloaded kit; the /update-kit command wraps it:

  python3 -I .starter-kit/tools/kit/update.py plan [--skip GLOB] [--modules a,b] [--value NAME=TEXT]
  python3 -I .starter-kit/tools/kit/update.py undo
  python3 -I .starter-kit/tools/kit/update.py verify
  python3 -I .starter-kit/tools/kit/update.py apply

``plan`` and ``undo`` only build the new files in .starter-kit/.update/files and print what would change.
``apply`` checks them, then writes them on a new branch and stages them; if a tool's test fails it puts
everything back. Committing is left to the caller. Git is the backup: a file that isn't committed is never
touched.
"""
import argparse
import collections
import concurrent.futures
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from changelog import all_sections, as_numbers, kit_version, manifest, matches, sections_between  # noqa: E402
from record import PLACEHOLDER, RECORD, fill, kit_files, module_of, placeholders, shape_problems  # noqa: E402

KIT = Path(__file__).resolve().parents[2]
ARCHIVE = "https://github.com/imagh/claude-project-starter-kit/archive/refs/tags/v%s.tar.gz"
VERSION = re.compile(r"\d+\.\d+\.\d+")
CONFLICT = re.compile(r"^(?:<<<<<<<|\|\|\|\|\|\|\||>>>>>>>) ", re.M)
OLD_SIDE = re.compile(r"^\|\|\|\|\|\|\| .*?^=======$", re.M | re.S)
SETTINGS = ".claude/settings.json"
SETUP_COMMAND = ".claude/commands/setup-kit.md"
MISSING = object()

Plan = collections.namedtuple("Plan", "writes deletes notes conflicts own")
"""``writes`` {path: bytes}, ``deletes`` [path], ``notes`` [text], ``conflicts`` [path], ``own`` {path: [the
project's own lines]}, which lets verify say which of them a merge lost."""


class Refused(Exception):
    """Why nothing was done, in words for the user."""


# --- git and download ------------------------------------------------------------------------------------

def git(root, *args, ok=(0,)):
    """Run git in the project and return its output as bytes."""
    done = subprocess.run(["git", *args], cwd=str(root), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if done.returncode not in ok:
        raise Refused("git %s failed: %s" % (args[0], done.stderr.decode("utf-8", "replace").strip()))
    return done.stdout


def git_file(root, commit, path):
    """A file's content in a commit, or None if it isn't there."""
    listed = git(root, "ls-tree", "-z", commit, "--", path)
    return git(root, "cat-file", "blob", listed.split()[2].decode()) if listed else None


def download(version, target):
    """Unpack a released kit into ``target``. False if that version was never released."""
    if not VERSION.fullmatch(version):
        raise Refused("'%s' is not a version" % version)
    with tempfile.TemporaryDirectory() as holder:
        archive = os.path.join(holder, "kit.tar.gz")
        got = subprocess.run(["curl", "-sSL", "--proto", "=https", "--max-time", "60", "-w", "%{http_code}", "-o", archive,
                              ARCHIVE % version], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        code = got.stdout.decode().strip()
        if code == "404":
            return False
        if got.returncode or code != "200":
            raise Refused("could not download kit %s (%s)" % (version, got.stderr.decode().strip() or "HTTP " + code))
        Path(target).mkdir(parents=True, exist_ok=True)
        if subprocess.run(["tar", "-xzf", archive, "-C", str(target), "--strip-components=1"]).returncode:
            raise Refused("could not unpack kit %s" % version)
    return True


# --- merging ---------------------------------------------------------------------------------------------

def merge_json(base, mine, new, where, notes):
    """Three-way merge of parsed JSON. Where both sides changed one value, the project's stays, with a note."""
    if new == base or mine == new:
        return mine
    if mine == base:
        return new
    if all(isinstance(side, dict) for side in (base, mine, new)):
        merged = {}
        for key in list(mine) + [k for k in new if k not in mine]:
            old, ours, theirs = (side.get(key, MISSING) for side in (base, mine, new))
            at = "%s.%s" % (where, key) if where else key
            if ours is MISSING:
                if old is MISSING:
                    merged[key] = theirs
                elif theirs != old:
                    notes.append("the kit changed %s, which you removed" % at)
            elif theirs is MISSING:
                if old is MISSING or ours != old:
                    merged[key] = ours
            elif old is MISSING and type(ours) is type(theirs) and isinstance(ours, (dict, list)):
                merged[key] = merge_json(type(ours)(), ours, theirs, at, notes)
            else:
                merged[key] = merge_json(old, ours, theirs, at, notes)
        return merged
    if all(isinstance(side, list) for side in (base, mine, new)):
        added = [x for x in new if x not in base and x not in mine]
        if added and [x for x in base if x not in new and x not in mine]:
            notes.append("the kit replaced an entry of %s that you had changed; check for a duplicate" % where)
        return [x for x in mine if x not in base or x in new] + added
    notes.append("the kit changed %s to %s; yours (%s) was kept" % (where, json.dumps(new), json.dumps(mine)))
    return mine


def merge_file(path, base, mine, new, labels, notes):
    """``(content, conflicted)`` for one file that both the kit and the project may have changed."""
    if mine in (base, new):
        return new, False
    if path.endswith(".json"):
        try:
            sides = [json.loads(side or b"{}") for side in (base, mine, new)]
        except ValueError:
            pass  # not valid JSON somewhere: merge it as text
        else:
            found = []
            merged = merge_json(*sides, "", found)
            notes += ["%s: %s" % (path, note) for note in found]
            if merged == sides[1]:
                return mine, False
            return (json.dumps(merged, indent=2, ensure_ascii=False) + "\n").encode("utf-8"), False
    with tempfile.TemporaryDirectory() as holder:
        names = []
        for name, content in (("mine", mine), ("base", base), ("new", new)):
            names.append(os.path.join(holder, name))
            Path(names[-1]).write_bytes(content)
        done = subprocess.run(["git", "merge-file", "-p", "--diff3", "-L", "this project", "-L", labels[0], "-L", labels[1],
                               *names], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if done.returncode > 127:
        raise Refused("%s could not be merged: %s" % (path, done.stderr.decode("utf-8", "replace").strip()))
    return done.stdout, done.returncode != 0


def lines_of(content):
    return [line.strip() for line in content.decode("utf-8", "replace").splitlines() if line.strip()]


def project_file(root, path):
    full = Path(root) / path
    return full.read_bytes() if full.is_file() else None


def compare(root, base, new, owned, skips, labels):
    """The Plan that takes the project from ``base`` to ``new`` (both ``{path: bytes}``)."""
    writes, deletes, notes, conflicts, own = {}, [], [], [], {}
    for path in sorted(set(base) | set(new)):
        old, theirs, ours = base.get(path), new.get(path), project_file(root, path)
        if old == theirs:
            continue
        if matches(path, skips):
            notes.append("%s: skipped, as you asked" % path)
        elif matches(path, owned) and (old is not None or ours is not None):
            if ours is not None:
                notes.append("%s: yours, not updated; the kit's own copy changed" % path)
        elif theirs is None:
            if ours == old:
                deletes.append(path)
            elif ours is not None:
                notes.append("%s: no longer part of the kit; kept because you changed it" % path)
        elif ours is None:
            if old is None:
                writes[path] = theirs
            else:
                notes.append("%s: changed in the kit, but this project doesn't have it" % path)
        else:
            merged, conflicted = merge_file(path, old or b"", ours, theirs, labels, notes)
            if conflicted:
                conflicts.append(path)
            if merged != ours or old is None:
                writes[path] = merged
                own[path] = sorted(set(lines_of(ours)) - set(lines_of(old or b"")))
    return Plan(writes, deletes, notes, conflicts, own)


# --- working out an unrecorded project -------------------------------------------------------------------

def infer_values(root, kits):
    """``{name: (answer, where, unsure)}`` read back from the project: a kit line with its blanks matched to a
    project line. ``unsure``: seen in one place only, on a line with several blanks, so where one answer ends and
    the next begins is a guess."""
    votes, seen_in = collections.defaultdict(collections.Counter), collections.defaultdict(dict)
    for files in kits:
        for path, content in sorted(files.items()):  # a fixed order, so every run gives the same answers
            ours = project_file(root, path)
            if ours is None:
                continue
            project_lines = set(lines_of(ours))
            for line in sorted(set(lines_of(content))):
                names = PLACEHOLDER.findall(line)
                if not names or len(re.sub(r"[\W_]", "", PLACEHOLDER.sub("", line))) < 6:
                    continue
                pattern, seen = "", set()
                for index, piece in enumerate(PLACEHOLDER.split(line)):
                    if index % 2 == 0:
                        pattern += re.escape(piece)
                    else:
                        pattern += "(?P=%s)" % piece if piece in seen else "(?P<%s>.+?)" % piece
                        seen.add(piece)
                for candidate in sorted(project_lines - {line}):
                    found = re.fullmatch(pattern, candidate)
                    if found and not PLACEHOLDER.search(candidate):
                        for name in seen:
                            votes[name][found.group(name)] += 1
                            shown = "%s: %s" % (path, around(found, name))
                            seen_in[name, found.group(name)].setdefault((path, candidate), (shown, len(seen) > 1))
    best = {name: counted.most_common(1)[0][0] for name, counted in sorted(votes.items())}
    answers = {}
    for name, value in best.items():
        places = list(seen_in[name, value].values())
        answers[name] = (value, places[0][0], len(places) == 1 and places[0][1])
    return answers


def around(found, name):
    """The matched line, cut to the text around the answer when it is long."""
    line, start = found.string, max(0, found.start(name) - 60)
    end = min(len(line), found.start(name) + 60)
    return ("…" if start else "") + line[start:end].strip() + ("…" if end < len(line) else "")


def distance(one, other):
    """How many lines differ, ignoring order."""
    a, b = (collections.Counter(lines_of(side)) for side in (one, other))
    return sum(((a - b) + (b - a)).values())


def closest(root, trees, owned):
    """``(version, base files)``: the release nearest to the project, and the kit text to compare each file with.

    A file identical to some release was never edited, so that copy is its base. Any other file is compared with
    the nearest release as a whole: guessing file by file goes wrong once a file is heavily edited."""
    paths = {path for files in trees.values() for path in files}
    totals = {version: sum(distance(files.get(path, b""), project_file(root, path) or b"") for path in paths if not matches(path, owned))
              for version, files in trees.items()}  # over every release's files, or a small old release always wins
    overall = min(trees, key=lambda version: (totals[version], as_numbers(version)))
    base = dict(trees[overall])
    for path in paths:
        ours = project_file(root, path)
        if ours is not None and any(files.get(path) == ours for files in trees.values()):
            base[path] = ours
    return overall, base


# --- plan ------------------------------------------------------------------------------------------------

def filled(files, about, kept, values):
    """The kit's files as this project would have them."""
    made = {}
    for path, content in files.items():
        module = module_of(path, about["modules"])
        if module and module not in kept:
            continue
        try:
            made[path] = fill(content.decode("utf-8"), about["modules"], kept, values).encode("utf-8")
        except UnicodeDecodeError:
            made[path] = content
    return made


def read_record(root, about):
    """The project's .claude/kit.json, or None if it has none."""
    content = project_file(root, RECORD)
    if content is None:
        return None
    try:
        made = json.loads(content.decode("utf-8"))
        wrong = shape_problems(made, about["modules"])
    except ValueError as error:
        wrong = [str(error)]
    if wrong:
        raise Refused("%s is not usable: %s" % (RECORD, "; ".join(wrong)))
    return made


def plan_update(root, kit, options):
    """Build the staged files that take the project to this kit's version."""
    about, target, work = manifest(kit), kit_version(kit), kit / ".update"
    changelog = (kit / "CHANGELOG.md").read_text(encoding="utf-8")
    made = read_record(root, about)
    given = dict(pair.split("=", 1) for pair in options.value if "=" in pair)
    latest = kit_files(kit)
    if made:
        start = made["version"]
        if start == target:
            print("Already up to date: this project has kit %s, the latest." % target)
            return
        if as_numbers(start) > as_numbers(target):
            raise Refused("the downloaded kit (%s) is older than the project's (%s)" % (target, start))
        if not download(start, work / "kits" / start):
            raise Refused("kit %s, which this project records, was never released" % start)
        kept, values = made["modules"], dict(made["values"], **given)
        base = filled(kit_files(work / "kits" / start), about, kept, values)
        origin = "recorded in " + RECORD
    else:
        if project_file(root, "CLAUDE.md") is None or not any(project_file(root, p) for p in latest if p.startswith(".claude/agents/")
                                                              or p.startswith("tools/agent/")):
            raise Refused("this project doesn't seem to use the kit yet; run /setup-kit instead")
        versions = [v for v, _ in all_sections(changelog) if as_numbers(v) < as_numbers(target)]
        with concurrent.futures.ThreadPoolExecutor(8) as pool:
            released = list(pool.map(lambda v: download(v, work / "kits" / v), versions))
        raw = {v: kit_files(work / "kits" / v) for v, there in zip(versions, released) if there}
        if not raw:
            raise Refused("no released kit to compare this project with")
        kept = [name for name, module in about["modules"].items()
                if any(matches(p, module["files"]) and project_file(root, p) is not None for p in latest)]
        if options.modules is not None:
            kept = [name for name in options.modules.split(",") if name]
        read = infer_values(root, list(raw.values()) + [latest])
        values = dict({name: value for name, (value, _, _) in read.items()}, **given)
        start, base = closest(root, {v: filled(files, about, kept, values) for v, files in raw.items()},
                              about["project_owned"])
        origin = "worked out by comparing files, since setup didn't record it"
    unknown = [name for name in kept if name not in about["modules"]]
    if unknown:
        raise Refused("unknown module: " + ", ".join(unknown))

    labels = ("kit " + start, "kit " + target)
    new = filled(latest, about, kept, values)
    plan = compare(root, base, new, about["project_owned"], options.skip, labels)
    if not made:
        absent = sorted(p for p in new if p in base and p not in plan.writes and project_file(root, p) is None)
        plan.notes.extend("%s: the kit has this, but this project never did or removed it" % p for p in absent)
    for path in git(root, "ls-files", "--others", "-z").decode("utf-8").split("\0"):
        if path in new and path not in plan.writes and project_file(root, path) == new[path]:
            plan.writes[path] = new[path]  # put there by the install script, not committed yet
    needed = placeholders(kit, kept)
    now = {"version": target, "modules": kept, "values": {n: v for n, v in values.items() if n in needed}, "updated_from": start}
    plan.writes[RECORD] = (json.dumps(now, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    news = sections_between(changelog, start, target)
    print("Update the starter kit: %s -> %s\nInstalled version: %s\nModules: %s" % (start, target, origin, ", ".join(kept) or "none"))
    if not made:
        print("Answers read from the project's files (a guess; correct one with --value NAME=TEXT):")
        for name, value in now["values"].items():
            print("  %s = %s" % (name, value))
            if name not in given:
                print("      read from " + read[name][1])
        unsure = ["%s = %s" % (name, value) for name, value in now["values"].items() if name not in given and read[name][2]]
        if unsure:
            print("\nAsk the user to confirm each of these, word for word (seen once, next to another answer, so the"
                  " split is a guess):\n  " + "\n  ".join(unsure))
    print("\n## What changed in the kit")
    for version, notes in news:
        print("\n%s\n%s" % (version, notes))
    save(root, kit, plan, "update", start, target)


def plan_undo(root, kit):
    """Build the staged files that reverse the last update, keeping what was changed since."""
    about = manifest(kit)
    current = read_record(root, about)
    commits = git(root, "log", "--format=%H", "--", RECORD).decode().split() if current else []
    for commit in commits:
        after = json.loads(git_file(root, commit, RECORD) or b"{}")
        if after.get("version") != current["version"] or not after.get("updated_from"):
            continue
        if not git(root, "rev-list", "--parents", "-n", "1", commit).split()[1:]:
            raise Refused("the history before the update is missing here; run 'git fetch --unshallow' first")
        earlier = git_file(root, commit + "^", RECORD)
        if earlier is None or json.loads(earlier).get("version") == after["updated_from"]:
            break
    else:
        raise Refused("there is no update to undo here")
    paths = [p for p in git(root, "diff", "--name-only", "--no-renames", "-z", commit + "^", commit).decode("utf-8").split("\0") if p]
    base, new = {}, {}
    for side, at in ((base, commit), (new, commit + "^")):
        side.update({p: content for p in paths for content in [git_file(root, at, p)] if content is not None})
    start, target = after["version"], after["updated_from"]
    plan = compare(root, base, new, about["project_owned"], [], ("kit " + start, "before the update"))
    if RECORD not in new and RECORD not in plan.deletes:
        plan.deletes.append(RECORD)
    print("Undo the starter kit update: %s -> %s\nReverses commit %s; work done since then stays." % (start, target, commit[:10]))
    save(root, kit, plan, "undo", start, target)


def blockers(root, plan):
    """Files that can't be changed safely, because git couldn't bring them back."""
    found, inside = [], Path(root).resolve()
    for path in list(plan.writes) + plan.deletes:
        full = Path(root) / path
        if full.is_symlink() or inside not in full.resolve().parents:
            found.append("%s: is a link, or leads out of the project" % path)
        elif full.exists() and not full.is_file():
            found.append("%s: is in the way and isn't a file" % path)
        elif subprocess.run(["git", "check-ignore", "-q", "--", path], cwd=str(root)).returncode == 0:
            found.append("%s: git ignores it, so it couldn't be restored" % path)
        else:
            state = git(root, "status", "--porcelain", "--", path).decode("utf-8", "replace")
            if state and not (state.startswith("??") and full.read_bytes() == plan.writes.get(path)):
                found.append("%s: has changes that aren't committed" % path)
    return found


def staged_name(path):
    """Where a file is staged: ``.claude/x`` as ``dot-claude/x``, so nothing loads the unfinished copy."""
    return "/".join("dot-" + part[1:] if part.startswith(".") else part for part in path.split("/"))


def fingerprint(root, paths):
    return {p: hashlib.sha256(content).hexdigest() for p in paths for content in [project_file(root, p)] if content is not None}


def save(root, kit, plan, kind, start, target):
    """Write the staged files and the state apply needs, and print what would happen."""
    stopped = blockers(root, plan)
    if stopped:
        raise Refused("these files can't be changed safely. Commit or move them, then plan again:\n  " + "\n  ".join(stopped))
    work = kit / ".update"
    for path, content in plan.writes.items():
        staged = work / "files" / staged_name(path)
        staged.parent.mkdir(parents=True, exist_ok=True)
        staged.write_bytes(content)
    touched = list(plan.writes) + plan.deletes
    gone = []
    if SETTINGS in touched:
        after = guard_entries(plan.writes.get(SETTINGS, b"{}"))
        gone = sorted(guard_entries(project_file(root, SETTINGS) or b"{}") - after)
        plan.notes.extend("%s: this removes the safety rule %s, as the kit did" % (SETTINGS, rule) for rule in gone)
    state = dict(allowed_to_go=gone, kind=kind, start=start, target=target, head=git(root, "rev-parse", "HEAD").decode().strip(),
                 writes=sorted(plan.writes), deletes=plan.deletes, notes=plan.notes, own=plan.own,
                 before=fingerprint(root, touched))
    (work / "state.json").write_text(json.dumps(state), encoding="utf-8")
    print("\n## What would change here")
    for title, paths in (("Added", [p for p in plan.writes if p not in state["before"]]),
                         ("Updated", [p for p in plan.writes if p in state["before"] and p not in plan.conflicts]),
                         ("Removed", plan.deletes), ("Notes", plan.notes)):
        if paths:
            print("\n%s:\n  %s" % (title, "\n  ".join(sorted(paths))))
    blanks = {}  # name: a line that uses it, from CLAUDE.md if it can be, since that is where rules are explained
    for path, content in sorted(plan.writes.items(), key=lambda item: (item[0] != "CLAUDE.md", item[0])):
        text, ours = OLD_SIDE.sub("", content.decode("utf-8", "replace")), project_file(root, path) or b""
        for name in set(PLACEHOLDER.findall(text)) - set(PLACEHOLDER.findall(ours.decode("utf-8", "replace"))):
            used = next(line for line in text.splitlines() if "{{%s}}" % name in line)
            blanks.setdefault(name, "%s\n      used in %s: %s" % (name, path, used.strip()))
    if blanks and kind == "update":
        print("\nNeeds an answer (plan again with --value NAME=TEXT for each):\n  " + "\n  ".join(blanks[name] for name in sorted(blanks)))
    if plan.conflicts:
        print("\nNeeds a decision (edit these copies, removing every conflict marker):")
        for path in plan.conflicts:
            print("  %s: %s" % (path, work / "files" / staged_name(path)))
    print("\nNothing in the project has changed yet.")


# --- verify and apply ------------------------------------------------------------------------------------

def guard_entries(content):
    """The deny rules and hook commands in a settings.json: what must not disappear by accident."""
    try:
        settings = json.loads(content.decode("utf-8"))
    except ValueError as error:
        raise Refused("%s is not valid JSON: %s" % (SETTINGS, error))
    found = {str(rule) for rule in settings.get("permissions", {}).get("deny", [])}
    for groups in settings.get("hooks", {}).values():
        found.update(hook.get("command", "") for group in groups for hook in group.get("hooks", []))
    return found


def load_state(kit):
    try:
        return json.loads((kit / ".update/state.json").read_text(encoding="utf-8"))
    except OSError:
        raise Refused("there is nothing planned; run plan (or undo) first")


def verify(root, kit, state):
    """``(problems, lost)``: what must be fixed in the staged files, and project lines they no longer have."""
    problems, lost = [], []
    for path in state["writes"]:
        content = (kit / ".update/files" / staged_name(path)).read_bytes()
        text, ours = content.decode("utf-8", "replace"), project_file(root, path) or b""
        if CONFLICT.search(text) and not CONFLICT.search(ours.decode("utf-8", "replace")):
            problems.append("%s: still has conflict markers" % path)
            continue
        new_blanks = set(PLACEHOLDER.findall(text)) - set(PLACEHOLDER.findall(ours.decode("utf-8", "replace")))
        if state["kind"] == "update" and new_blanks:
            problems.append("%s: fill in %s" % (path, ", ".join("{{%s}}" % name for name in sorted(new_blanks))))
        try:
            if path.endswith(".json"):
                json.loads(text)
            elif path.endswith(".py"):
                compile(text, path, "exec")
        except (ValueError, SyntaxError) as error:
            problems.append("%s: is not valid (%s)" % (path, error))
            continue
        if path == SETTINGS:
            gone = guard_entries(ours or b"{}") - guard_entries(content) - set(state["allowed_to_go"])
            problems += ["%s: the safety rule %s would be lost" % (path, rule) for rule in sorted(gone)]
        if path != RECORD and not path.endswith(".json"):
            kept = set(lines_of(content))
            lost += ["%s: %s" % (path, line) for line in state["own"].get(path, []) if line not in kept]
    return problems, lost


def run_tool_tests(root, paths):
    """The output of the first failing tools' tests among those the update touches, or None."""
    for folder in sorted({"/".join(p.split("/")[:2]) for p in paths if p.startswith("tools/") and p.count("/") > 1}):
        if list((Path(root) / folder).glob("test_*.py")):
            done = subprocess.run([sys.executable, "-I", "-B", "-m", "unittest", "discover", "-s", folder],
                                  cwd=str(root), stdout=subprocess.PIPE, stderr=subprocess.STDOUT)  # -B: leave no cache
            if done.returncode:
                return "%s:\n%s" % (folder, done.stdout.decode("utf-8", "replace")[-3000:])
    return None


def apply(root, kit):
    """Write the staged files on a new branch and stage them, or leave the project exactly as it was."""
    state = load_state(kit)
    writes, deletes = state["writes"], list(state["deletes"])
    if git(root, "rev-parse", "HEAD").decode().strip() != state["head"] or fingerprint(root, writes + deletes) != state["before"]:
        raise Refused("the project changed since the preview; run plan again")
    problems, lost = verify(root, kit, state)
    if problems:
        raise Refused("fix these in the staged copies first:\n  " + "\n  ".join(problems))
    if git(root, "diff", "--cached", "--name-only"):
        raise Refused("other changes are already staged; commit or unstage them first")

    branch = "chore/%s-kit-%s" % (state["kind"], state["target"] if state["kind"] == "update" else state["start"])
    back = git(root, "branch", "--show-current").decode().strip()
    originals = {p: project_file(root, p) for p in writes + deletes}
    git(root, "switch", "-c", branch)
    try:
        for path in writes:
            target = Path(root) / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((kit / ".update/files" / staged_name(path)).read_bytes())
            if originals[path] is None and state["kind"] == "update" and os.access(str(kit / path), os.X_OK):
                target.chmod(0o755)
        for path in deletes:
            (Path(root) / path).unlink()
        failed = run_tool_tests(root, writes + deletes)
        if failed:
            raise Refused("the tools' tests failed, so everything was put back.\n" + failed)
        git(root, "add", "-A", "--", *writes, *deletes)
    except BaseException:
        for path, content in originals.items():
            target = Path(root) / path
            if content is not None:
                target.write_bytes(content)
            elif target.exists():
                target.unlink()
        git(root, "reset", "-q")
        git(root, "switch", *([back] if back else ["--detach", state["head"]]))
        git(root, "branch", "-D", branch)
        raise
    leftover = Path(root) / SETUP_COMMAND
    removed = leftover.is_file() and not git(root, "ls-files", "--", SETUP_COMMAND)
    if removed:
        leftover.unlink()  # the install script's copy; a project that is set up doesn't need it
    if state["kind"] == "update":
        message = "chore: update starter kit %s to %s" % (state["start"], state["target"])
    else:
        message = "chore: undo starter kit update %s to %s" % (state["start"], state["target"])
    staged = set(git(root, "diff", "--cached", "--name-only", "--no-renames", "-z").decode("utf-8").split("\0")) - {""}
    print("Staged %d files on branch %s; the tools' tests passed." % (len(staged), branch))
    same = sorted(set(writes) - staged)
    if same:
        print("Unchanged, because the merged text is the same as yours: " + ", ".join(same))
    if removed:
        print("Deleted %s: the install script's uncommitted copy, not needed after setup." % SETUP_COMMAND)
    report(state["notes"], lost)
    print("\nNext: commit exactly what is staged, as one commit: %s" % message)


def report(notes, lost):
    if notes:
        print("\nNotes for the pull request:\n  " + "\n  ".join(notes))
    if lost:
        print("\nLines of this project that are no longer there; list them in the pull request:\n  " + "\n  ".join(lost))


def main(argv, root=None, kit=KIT):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=("plan", "undo", "verify", "apply"))
    parser.add_argument("--skip", action="append", default=[], metavar="GLOB", help="leave these files as they are")
    parser.add_argument("--modules", help="the modules this project uses, if none are recorded")
    parser.add_argument("--value", action="append", default=[], metavar="NAME=TEXT", help="a placeholder's answer")
    options = parser.parse_args(argv)
    try:
        root = Path(root or git(Path.cwd(), "rev-parse", "--show-toplevel").decode().strip())
        if options.action in ("plan", "undo"):
            shutil.rmtree(str(kit / ".update"), ignore_errors=True)
            if options.action == "plan":
                plan_update(root, kit, options)
            else:
                plan_undo(root, kit)
        elif options.action == "verify":
            state = load_state(kit)
            problems, lost = verify(root, kit, state)
            if problems:
                raise Refused("fix these in the staged copies:\n  " + "\n  ".join(problems))
            print("The staged files are ready to apply.")
            report(state["notes"], lost)
        else:
            apply(root, kit)
    except Refused as reason:
        print("starter kit: %s" % reason, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
