---
description: Plan a task via the architect subagent (writes a TDD-ordered plan to docs/plans/)
context: fork
agent: architect
---

Produce an implementation plan for the following task, per CLAUDE.md §6 and
`docs/plans/_TEMPLATE.md` — a TDD-ordered step list, the required documentation updates, and
the incremental PR breakdown. Ground it in the real code; do not implement application code.

Name issues, steps and branches by their `{{CODE_PREFIX}}` code, and never write a bare issue number (CLAUDE.md §6, *Issue codes*).

$ARGUMENTS
