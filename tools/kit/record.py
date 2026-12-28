"""What a project installed from the kit: .claude/kit.json, and how the kit's files look once filled in.

  python3 -I .starter-kit/tools/kit/record.py     check .claude/kit.json in the current project

The record is {"version": "1.8.0", "modules": ["graphify"], "values": {"PROJECT_NAME": "Widget"}}. Updates fill
the values into the old and the new kit before comparing them, so a project's name is never a conflict.
"""
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from changelog import kit_version, manifest, matches  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
RECORD = ".claude/kit.json"
PLACEHOLDER = re.compile(r"\{\{([A-Z_]+)\}\}")
MODULE_NAME = re.compile(r"(?:<!--|#) MODULE ([a-z-]+)(?:: BEGIN| \()")
SKIPPED_DIRS = {".git", "__pycache__", "graphify-out", "node_modules", ".starter-kit", ".update"}

_MARKER = r"(?:<!-- MODULE {name}: {end} -->|# MODULE {name}: {end}\b)"
_WHOLE_LINE = r"(?:(?<=\n)|\A)[ \t]*{0}[ \t]*(?:\n|\Z)"
_SETUP_LINES = re.compile(_WHOLE_LINE.format(r"<!-- SETUP:(?:(?!-->).)*-->"), re.S)
_SETUP_INLINE = re.compile(r"[ \t]*<!-- SETUP:(?:(?!-->).)*-->", re.S)
_SETUP_TRAILING = re.compile(r"(?m)(?<=\S)[ \t]+# SETUP:.*$")


def kit_files(kit):
    """``{path: bytes}`` for every file of the kit that projects receive. Links are ignored."""
    kit, kept = Path(kit), {}
    kit_only = manifest(ROOT)["kit_only"] if not (kit / "tools/kit/manifest.json").exists() else manifest(kit)["kit_only"]
    for folder, dirs, names in os.walk(str(kit)):
        dirs[:] = [d for d in dirs if d not in SKIPPED_DIRS]
        for name in names:
            full = Path(folder) / name
            path = full.relative_to(kit).as_posix()
            if not full.is_symlink() and not matches(path, kit_only):
                kept[path] = full.read_bytes()
    return kept


def module_of(path, modules):
    """The optional module a file belongs to, or None."""
    return next((name for name, module in modules.items() if matches(path, module["files"])), None)


def fill(text, modules, kept, values):
    """A kit file as setup leaves it: declined modules, markers and setup notes gone, values filled in.

    ``modules`` is every module's name and ``kept`` the ones this project uses. A placeholder without a value stays.
    """
    for name in modules:
        begin, end = (_MARKER.format(name=re.escape(name), end=word) for word in ("BEGIN", "END"))
        if name not in kept:
            text = re.sub(r"(?s)(?:(?<=\n)|\A)[ \t]*%s[ \t]*\n.*?%s[ \t]*(?:\n|\Z)" % (begin, end), "", text)
            text = re.sub(r"(?s)%s.*?%s" % (begin, end), "", text)
        for marker in (begin, end):
            text = re.sub(_WHOLE_LINE.format(marker), "", text)
            text = re.sub(marker, "", text)
    text = _SETUP_TRAILING.sub("", _SETUP_INLINE.sub("", _SETUP_LINES.sub("", text)))
    return PLACEHOLDER.sub(lambda found: values.get(found.group(1), found.group(0)), text)


def placeholders(kit, kept):
    """The placeholders a project with these modules must have a value for."""
    about, names = manifest(kit), set()
    for path, content in kit_files(kit).items():
        module = module_of(path, about["modules"])
        if matches(path, about["project_owned"]) or (module and module not in kept):
            continue
        names.update(PLACEHOLDER.findall(fill(content.decode("utf-8", "ignore"), about["modules"], kept, {})))
    return names


def shape_problems(made, known_modules):
    """What makes a record unusable, whatever its version."""
    if not isinstance(made, dict):
        return ["it must be a JSON object with version, modules and values"]
    problems = []
    if not re.fullmatch(r"\d+\.\d+\.\d+", str(made.get("version"))):
        problems.append("version must look like 1.8.0")
    modules, values = made.get("modules"), made.get("values")
    if not isinstance(modules, list) or not all(isinstance(m, str) for m in modules):
        problems.append("modules must be a list of names (empty for none)")
    else:
        problems += ["unknown module '%s'; the modules are %s" % (m, ", ".join(sorted(known_modules)))
                     for m in modules if m not in known_modules]
    if not isinstance(values, dict) or not all(isinstance(v, str) for v in values.values()):
        problems.append("values must map each placeholder's name to its text")
    return problems


def problems(made, kit):
    """What is wrong with a record that setup has just written from ``kit``."""
    found = shape_problems(made, manifest(kit)["modules"])
    if found:
        return found
    if made["version"] != kit_version(kit):
        found.append("version is %s but this kit is %s" % (made["version"], kit_version(kit)))
    needed = placeholders(kit, made["modules"])
    everything = placeholders(kit, list(manifest(kit)["modules"]))
    found += ["values has no %s (use \"\" if you removed that rule)" % name for name in sorted(needed - set(made["values"]))]
    found += ["values has %s, which the kit doesn't use" % name for name in sorted(set(made["values"]) - everything)]
    return found


def main():
    try:
        made = json.loads(Path(RECORD).read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        print("%s: %s" % (RECORD, error), file=sys.stderr)
        return 1
    found = problems(made, ROOT)
    for problem in found:
        print("%s: %s" % (RECORD, problem), file=sys.stderr)
    if not found:
        print("%s is complete (kit %s)" % (RECORD, made["version"]))
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
