"""Release notes for the starter kit, kept in CHANGELOG.md.

  changelog.py notes VERSION     print that version's notes, then how to update or revert (the release workflow
                                 publishes this)
  changelog.py check BASE_REF    fail if this branch changes what projects receive without a new version
                                 and complete notes (runs on every pull request)
"""
import fnmatch
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PARTS = ("Added", "Behaviour changes", "Action needed", "How to check")
VERSION_LINE = re.compile(r"^\*\*Version (\d+\.\d+\.\d+)\*\*", re.M)
UPDATE_OR_REVERT = """
### Update or revert
- **Get this version:** run `/update-kit` in your project. Set up before 1.8.0? Run the
  [install command](https://github.com/imagh/claude-project-starter-kit#quick-start) and restart Claude Code first.
- **Don't like it?** Run `/update-kit undo`. It reverses the last update, keeps the work you've done since, and
  opens a PR for you to merge. [More about going back](https://github.com/imagh/claude-project-starter-kit/blob/main/docs/GUIDE.md#go-back)."""
HEADING = re.compile(r"^## (\d+\.\d+\.\d+)[ \t]*$", re.M)


def as_numbers(version):
    """``1.10.0`` as ``(1, 10, 0)``, so versions compare as numbers."""
    return tuple(int(part) for part in version.split("."))


def manifest(root):
    """Which of the kit's files are which (manifest.json)."""
    return json.loads((Path(root) / "tools/kit/manifest.json").read_text(encoding="utf-8"))


def matches(path, patterns):
    """Whether a repo path matches any of the patterns; ``*`` also crosses folders."""
    return any(fnmatch.fnmatchcase(path, pattern) for pattern in patterns)


def read_version(readme):
    """The kit version in the README's text, or None."""
    found = VERSION_LINE.search(readme)
    return found.group(1) if found else None


def kit_version(root):
    """The version of the kit in ``root``."""
    version = read_version((Path(root) / "README.md").read_text(encoding="utf-8"))
    if version is None:
        raise ValueError("README.md has no '**Version X.Y.Z**' line")
    return version


def all_sections(text):
    """``[(version, notes)]`` in the order they appear."""
    pieces = HEADING.split(text)
    return [(version, notes.strip()) for version, notes in zip(pieces[1::2], pieces[2::2])]


def section(text, version):
    """One version's notes, or None."""
    return dict(all_sections(text)).get(version)


def sections_between(text, old, new):
    """``[(version, notes)]`` for every version after ``old``, up to and including ``new``."""
    return [(v, notes) for v, notes in all_sections(text) if as_numbers(old) < as_numbers(v) <= as_numbers(new)]


def entry_problems(text, version):
    """What is missing from a version's notes."""
    notes = section(text, version)
    if notes is None:
        return ["CHANGELOG.md has no section for %s: add '## %s'" % (version, version)]
    problems = []
    for part in PARTS:
        found = re.search(r"^### %s[ \t]*\n(.*?)(?=^### |\Z)" % re.escape(part), notes + "\n", re.M | re.S)
        if not found or not found.group(1).strip():
            problems.append("CHANGELOG.md %s: fill in '### %s' (write '- None.' if there is nothing)" % (version, part))
    return problems


def _git(root, *args):
    done = subprocess.run(["git", *args], cwd=str(root), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if done.returncode:
        raise ValueError("git %s: %s" % (args[0], done.stderr.decode("utf-8", "replace").strip()))
    return done.stdout.decode("utf-8")


def check(root, base_ref):
    """Problems with this branch's version and notes, compared with where it left ``base_ref``."""
    fork = _git(root, "merge-base", base_ref, "HEAD").strip()
    names = _git(root, "diff", "--name-only", "--no-renames", "-z", fork, "HEAD").split("\0")
    received = [n for n in names if n and not matches(n, manifest(root)["kit_only"])]
    version, before = kit_version(root), read_version(_git(root, "show", fork + ":README.md"))
    problems = entry_problems((Path(root) / "CHANGELOG.md").read_text(encoding="utf-8"), version)
    if before and as_numbers(version) < as_numbers(before):
        problems.append("README.md: version %s is lower than %s" % (version, before))
    elif received and version == before:
        problems.append("projects receive %s, so raise the version in README.md above %s and describe the change "
                        "in CHANGELOG.md" % (", ".join(received), before))
    return problems


def main(argv):
    if len(argv) != 2 or argv[0] not in ("notes", "check"):
        print(__doc__, file=sys.stderr)
        return 2
    if argv[0] == "check":
        problems = check(ROOT, argv[1])
    else:
        text = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        problems = entry_problems(text, argv[1])
        if not problems:
            print(section(text, argv[1]))
            print(UPDATE_OR_REVERT)
    for problem in problems:
        print("::error::" + problem, file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
