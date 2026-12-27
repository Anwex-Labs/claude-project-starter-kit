---
description: Show the GitHub project board — what is in progress, in review, and next — or update an issue's status
---

Report the state of work from the GitHub board (CLAUDE.md §6.1). GitHub is the source of truth;
do not infer status from plan files or memory.

1. `python3 -I tools/github/board.py list` (add `--status`, `--label`, `--milestone` filters if
   the user named any). Read one issue in detail only when asked (`gh issue view <n>`).
2. Reply in a few lines, grouped **In progress → In review → Todo** (Todo ordered by milestone,
   then `priority:P0` before P1 before P2), each as `<title> (#<n>) (<area>, <priority>)`, the title leading with its code. Flag
   anything `blocked`, anything In progress with no open PR (`gh pr list --search "<n>"`), and
   open issues missing an area, type or priority label or a milestone.
3. If the user asks to change something ("move 12 to In review", "add a bug for …", "label 7
   P0"), do it with `board.py move`, `gh issue create … --project "{{PROJECT_BOARD_TITLE}}"` or
   `gh issue edit`, then confirm what changed. Never delete or close issues unless the user asks.

Name issues, steps and branches by their `{{CODE_PREFIX}}` code, and never write a bare issue number (CLAUDE.md §6, *Issue codes*).

$ARGUMENTS
