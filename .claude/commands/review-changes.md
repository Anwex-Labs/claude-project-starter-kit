---
description: Review the current diff via the code-reviewer subagent (compact report)
context: fork
agent: code-reviewer
---

Review the current working-tree diff against CLAUDE.md — correctness, TDD & test quality,
documentation, security (Rule C), the abstraction bar, and commit/PR sizing (§6). Produce one
compact report with a clear verdict (approve / minor / changes requested); do not modify code.

Name issues, steps and branches by their `{{CODE_PREFIX}}` code, and never write a bare issue number (CLAUDE.md §6, *Issue codes*).

$ARGUMENTS
