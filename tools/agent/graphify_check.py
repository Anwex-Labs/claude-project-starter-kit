"""A Claude Code SessionStart hook: tells the session to ask the user to install graphify when it is missing.

graphify (CLAUDE.md "graphify") must be installed by the user, at the version this repo pins, with its git
hooks. This checks three things, and for each one that fails prints an instruction the session receives as
context: ask the user to run the exact command, do not install anything yourself, and grep and read files as
usual meanwhile. When everything is in place it prints nothing.

Wiring: `.claude/settings.json` runs `python3 -I "$CLAUDE_PROJECT_DIR/tools/agent/graphify_check.py"` on
SessionStart. It always exits 0 and any error prints nothing: a broken check must never get in the way of a
session. Python 3.9+, standard library only.
"""

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Callable, List, Optional

PINNED_VERSION = "0.9.97"
"""SETUP: the version you vetted (SETUP.md, graphify module). Keep in step with CLAUDE.md "graphify" and the README; re-vet graphify's hook on any change."""

UV_PATH = Path.home() / ".local" / "bin" / "graphify"
"""Where `uv tool install` puts it, and the path `.claude/settings.json` calls."""


def find_graphify() -> Optional[str]:
    """The graphify executable, preferring uv's tool path; None if absent."""
    if UV_PATH.is_file() and os.access(UV_PATH, os.X_OK):
        return str(UV_PATH)
    return shutil.which("graphify")


def graphify_version(path: str) -> str:
    """`graphify --version` output, or "" if it can't be run."""
    try:
        done = subprocess.run([path, "--version"], capture_output=True, text=True, timeout=5, check=False)
    except (OSError, subprocess.SubprocessError):
        return ""
    return done.stdout


def read_post_commit() -> Optional[str]:
    """This clone's post-commit hook, or None if there is none."""
    try:
        hook = subprocess.run(
            ["git", "rev-parse", "--git-path", "hooks/post-commit"],
            capture_output=True,
            text=True,
            timeout=5,
            check=True,
        ).stdout.strip()
        return Path(hook).read_text()
    except (OSError, subprocess.SubprocessError):
        return None


def problems(
    find: Callable[[], Optional[str]],
    version_of: Callable[[str], str],
    read_post_commit: Callable[[], Optional[str]],
) -> List[str]:
    """What is missing, each as an instruction for the session; empty when graphify is ready."""
    path = find()
    if path is None:
        return [
            "graphify is not installed. Ask the user to install it: "
            f"`uv tool install graphifyy=={PINNED_VERSION}` then `graphify hook install`."
        ]
    found = []
    match = re.search(r"(\d+\.\d+\.\d+)", version_of(path))
    if match is None or match.group(1) != PINNED_VERSION:
        installed = f"graphify {match.group(1)} is" if match else "an unknown graphify version is"
        found.append(
            f"{installed} installed, but this repo pins {PINNED_VERSION}. Ask the user to run "
            f"`uv tool install --force graphifyy=={PINNED_VERSION}`."
        )
    hook = read_post_commit()
    if hook is None or "graphify" not in hook:
        found.append(
            "graphify's git hooks are not installed, so the graph will go stale. "
            "Ask the user to run `graphify hook install`."
        )
    return found


def main(
    find: Callable[[], Optional[str]] = find_graphify,
    version_of: Callable[[str], str] = graphify_version,
    read_post_commit: Callable[[], Optional[str]] = read_post_commit,
    out=sys.stdout,
) -> int:
    """Hook entry point: prints instructions for the session when needed; always returns 0."""
    try:
        found = problems(find, version_of, read_post_commit)
    except Exception:  # noqa: BLE001 — fail open: a broken check must not disturb the session
        return 0
    if found:
        out.write(
            'graphify check (CLAUDE.md "graphify"):\n'
            + "".join(f"- {line}\n" for line in found)
            + "Do not install it yourself; ask the user in your first reply. "
            "Until it is fixed, grep and read files as usual.\n"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
