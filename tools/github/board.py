"""List and move this repo's issues on its GitHub project board (CLAUDE.md §6.1).

Agents and people use it instead of raw `gh project` calls, which need the board's node IDs:

    python3 -I tools/github/board.py list [--status S] [--label L] [--milestone M]
    python3 -I tools/github/board.py move <issue> "<status>"    # adds the issue to the board if missing
    python3 -I tools/github/board.py add <issue>                # adds the issue as Todo

Settings are `board.json` beside this file. Every GitHub call goes through the `gh` CLI (its token
needs the `project` scope). A status is checked against `board.json` before anything is sent, and
against the board's own options before an issue is added, so a typo changes nothing. Exit codes:
0 done, 1 refused or GitHub failed (reason on stderr), 2 bad arguments. Python 3.9+, standard
library only.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional, TextIO

CONFIG_PATH = Path(__file__).resolve().parent / "board.json"

Runner = Callable[[list], str]
"""Runs `gh <args>` and returns its stdout; raises BoardError on failure."""


class BoardError(Exception):
    """A refusal or a failed GitHub call, with a message fit to show the user."""


@dataclass(frozen=True)
class Item:
    """One issue on the board."""

    number: int
    title: str
    status: Optional[str]
    labels: tuple
    milestone: Optional[str]


def load_config(path: Path = CONFIG_PATH) -> dict:
    """The board settings: owner, repo, project_number, project_title, status_field, statuses."""
    return json.loads(path.read_text())


def run_gh(args: list) -> str:
    """Run the real `gh` CLI."""
    try:
        done = subprocess.run(["gh", *args], capture_output=True, text=True, check=False)
    except FileNotFoundError as exc:
        raise BoardError("the gh CLI is not installed") from exc
    if done.returncode != 0:
        raise BoardError(done.stderr.strip() or f"gh exited with {done.returncode}")
    return done.stdout


class Board:
    """The project board for one repo, read and changed through `gh`."""

    def __init__(self, config: dict, run: Runner):
        if config.get("project_number") is None:
            raise BoardError("project_number is not set in tools/github/board.json (board not set up yet)")
        self.config = config
        self.run = run
        self._where = [str(config["project_number"]), "--owner", config["owner"]]

    def items(self) -> list:
        """This repo's issues on the board, in status order (as in board.json), then by number."""
        raw = json.loads(self.run(["project", "item-list", *self._where, "--format", "json", "--limit", "1000"]))
        items = [item for item in map(self._parse, raw.get("items", [])) if item is not None]
        order = {status.lower(): i for i, status in enumerate(self.config["statuses"])}
        return sorted(items, key=lambda it: (order.get((it.status or "").lower(), len(order)), it.number))

    def move(self, number: int, status: str) -> str:
        """Put the issue in `status`, adding it to the board first if needed. Returns the status's name."""
        wanted = self._configured_status(status)
        field_id, option_id = self._status_option(wanted)
        project_id = json.loads(self.run(["project", "view", *self._where, "--format", "json"]))["id"]
        url = f"https://github.com/{self.config['repo']}/issues/{number}"
        item_id = json.loads(self.run(["project", "item-add", *self._where, "--url", url, "--format", "json"]))["id"]
        self.run(
            [
                "project",
                "item-edit",
                "--id",
                item_id,
                "--project-id",
                project_id,
                "--field-id",
                field_id,
                "--single-select-option-id",
                option_id,
            ]
        )
        return wanted

    def _configured_status(self, status: str) -> str:
        for known in self.config["statuses"]:
            if known.lower() == status.strip().lower():
                return known
        raise BoardError(f"Unknown status '{status}'. Use one of: {', '.join(self.config['statuses'])}")

    def _status_option(self, status: str) -> tuple:
        fields = json.loads(self.run(["project", "field-list", *self._where, "--format", "json"]))["fields"]
        name = self.config["status_field"]
        field = next((f for f in fields if f.get("name") == name and "options" in f), None)
        if field is None:
            raise BoardError(f"The board has no single-select field named '{name}'")
        for option in field["options"]:
            if option["name"].lower() == status.lower():
                return field["id"], option["id"]
        options = ", ".join(option["name"] for option in field["options"])
        raise BoardError(f"The board has no '{status}' option in '{name}'. It has: {options}")

    def _parse(self, raw: dict) -> Optional[Item]:
        content = raw.get("content") or {}
        if content.get("type") != "Issue" or content.get("repository") != self.config["repo"]:
            return None
        milestone = raw.get("milestone")
        if isinstance(milestone, dict):
            milestone = milestone.get("title")
        labels = tuple(label["name"] if isinstance(label, dict) else label for label in raw.get("labels") or [])
        return Item(int(content["number"]), content.get("title", ""), raw.get("status"), labels, milestone or None)


def matches(item: Item, status: Optional[str], label: Optional[str], milestone: Optional[str]) -> bool:
    """Whether the item passes every given filter (each compared case-insensitively)."""
    if status and (item.status or "").lower() != status.strip().lower():
        return False
    if label and label.strip().lower() not in {name.lower() for name in item.labels}:
        return False
    if milestone and (item.milestone or "").lower() != milestone.strip().lower():
        return False
    return True


def format_item(item: Item) -> str:
    """`#12  In progress  Title  [area:app, priority:P0]  (Release 1)`."""
    line = f"#{item.number}  {item.status or 'No status'}  {item.title}  [{', '.join(item.labels)}]"
    return f"{line}  ({item.milestone})" if item.milestone else line


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="board.py", description="This repo's issues on its GitHub project board.")
    commands = parser.add_subparsers(dest="command", required=True)
    listing = commands.add_parser("list", help="list issues on the board")
    listing.add_argument("--status")
    listing.add_argument("--label")
    listing.add_argument("--milestone")
    move = commands.add_parser("move", help="set an issue's status (adds it to the board if missing)")
    move.add_argument("issue", type=int)
    move.add_argument("status")
    add = commands.add_parser("add", help="add an issue to the board as Todo")
    add.add_argument("issue", type=int)
    return parser


def main(
    argv: list, run: Runner = run_gh, config: Optional[dict] = None, out: TextIO = sys.stdout, err: TextIO = sys.stderr
) -> int:
    """Entry point: 0 done, 1 refused or GitHub failed, 2 bad arguments."""
    stderr, sys.stderr = sys.stderr, err  # argparse writes usage errors to sys.stderr
    try:
        args = _parser().parse_args(argv)
    except SystemExit as exit_:
        return int(exit_.code or 0)
    finally:
        sys.stderr = stderr
    try:
        board = Board(config if config is not None else load_config(), run)
        if args.command == "list":
            shown = [item for item in board.items() if matches(item, args.status, args.label, args.milestone)]
            out.write("\n".join(map(format_item, shown)) + "\n" if shown else "No issues match.\n")
        else:
            status = args.status if args.command == "move" else board.config["statuses"][0]
            out.write(f"#{args.issue} → {board.move(args.issue, status)}\n")
    except BoardError as exc:
        err.write(f"board: {exc}\n")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
