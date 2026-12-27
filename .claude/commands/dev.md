---
description: Implement an approved plan (senior-full-stack-dev, strict TDD), then auto-review
---

Implement the following plan/task, then review it — you are the orchestrator, delegating to
the two subagents (do not implement or review yourself):

<!-- MODULE github-tracking: BEGIN -->
0. Find the work's GitHub issue (from the plan's PR table, or the task) and move it to
   **In progress** (`python3 -I tools/github/board.py move <n> "In progress"`; CLAUDE.md §6.1).
   If there is none, create it first.
<!-- MODULE github-tracking: END -->
1. Delegate to the **`senior-full-stack-dev`** subagent to implement it step by step under
   strict TDD (Red → Green → Refactor), keeping the whole suite green and updating every
   required documentation surface.
2. When it finishes, **automatically** delegate to the **`code-reviewer`** subagent to review
   the resulting diff, and surface its compact report to the user.
<!-- MODULE github-tracking: BEGIN -->
3. Comment progress on the issue (what was built, what is left). Proposed follow-ups become new issues
   once the user agrees. When a PR is opened, it says `Closes #<n> (<code>)` and the issue moves to **In review**.
<!-- MODULE github-tracking: END -->

Per CLAUDE.md §8, the developer and reviewer run on the model and effort of the work's tier (the
plan's PR table names it; developer: T1 `sonnet`/`medium`, T2 and T3 `sonnet`/`xhigh`; reviewer: a fresh
`code-reviewer` on `opus` for T3, otherwise Sonnet); a user's explicit model choice wins, and you escalate
the developer to `opus` if it misses the same review item twice — say so if you do. Do not commit, push, or
merge unless the user asks; keep commits small and single-purpose (§6). To run a whole PR and end
the session after it, use `/orchestrate-pr`.

Name issues, steps and branches by their `{{CODE_PREFIX}}` code, and never write a bare issue number (CLAUDE.md §6, *Issue codes*).

$ARGUMENTS
