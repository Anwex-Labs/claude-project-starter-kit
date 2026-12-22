# tools/github

## Purpose
Lets agents and people list and move this repo's issues on the GitHub project board
(`project_title` in `board.json`, owned by `owner`) without knowing its node IDs (CLAUDE.md §6.1).

## Responsibilities & boundaries
`board.py` lists the board's issues for this repo, and sets an issue's **Status**, adding the
issue to the board first if needed. It does not create, edit, label or close issues; use `gh issue`
for those. Draft items and other repositories' issues on the board are ignored.

A status is checked twice before anything changes: against `board.json`, then against the board's
own Status options. So a typo never adds an issue or changes a status.

## Public interface
```bash
python3 -I tools/github/board.py list [--status S] [--label L] [--milestone M]
python3 -I tools/github/board.py move <issue> "<Todo|In progress|In review|Done>"
python3 -I tools/github/board.py add <issue>            # = move <issue> Todo
```
`list` prints one line per issue, in the order of the statuses in `board.json`, then by number:
`#12  In progress  Add a record  [area:app, type:feature, priority:P0]  (Release 1)`.
Filters compare case-insensitively. Exit codes: 0 done, 1 refused or GitHub failed (reason on
stderr), 2 bad arguments.

## Data it owns
None. GitHub holds the state.

## Configuration
`board.json` (static, checked in):

| Key | Meaning |
|---|---|
| `owner` | Org or user that owns the project |
| `repo` | `owner/name` of the repo whose issues are listed |
| `project_number` | The project's number (from its URL) |
| `project_title` | Its title, for `gh issue create --project` |
| `status_field` | The single-select field holding the status |
| `statuses` | The statuses, in workflow order |

## Dependencies
Python 3.9+ standard library and the `gh` CLI, signed in with the `project` scope
(`gh auth refresh -h github.com -s project`).

## How to run & test
`python3 -I -m unittest discover -s tools/github`. The tests drive `board.py` against an
in-memory fake of `gh project`, asserting on the board's resulting state. They also run in the
pre-push hook (`tests-github-board`).
