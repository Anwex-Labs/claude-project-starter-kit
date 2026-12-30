---
description: Show what the starter kit can do in this project, how to use it, and what to do next (or answer a question about it)
---

Help the user use the starter kit in **this** project. Read only; change nothing. Write plainly and briefly,
for someone who has never seen the kit.

**If the user asked something below**, answer just that in a few lines, from the project's own files
(`CLAUDE.md` by section, the command's file, `tools/agent/README.md`), and name the command to run. If the
files don't say, say so.

**Otherwise**, look at the project with a few cheap calls (`ls .claude/commands docs/product docs/plans`,
`git status -sb`, and `gh pr list` only if `gh` works; no full reads), then reply with these three parts and
nothing else:

1. **What to do next**: one line with the exact command. Take the first that fits:
   - placeholders in double braces are still in `CLAUDE.md` → `/setup-kit quick`
   - an open pull request → review and merge it (only people merge)
   - uncommitted code changes → `/review-changes`
   - a plan in `docs/plans/` (not `_TEMPLATE.md`) that isn't built yet → `/orchestrate-pr`, or `/dev` for a
     small one
   - no PRD in `docs/product/` (only `_TEMPLATE.md`, or nothing) → `/prd`
   - otherwise → `/architect` with the next requirement, such as `/architect R1`
2. **Commands**: the table below, with only the rows whose file is in `.claude/commands/`.
3. **Good to know**: the list below.

| Command | Use it to | Example |
|---|---|---|
| `/prd` | Write or update what you're building | `/prd a bookmark manager with tags` |
| `/design` | Draw screens and get them approved before building | `/design search` |
| `/architect` | Turn a feature or fix into a step-by-step plan | `/architect R1` |
| `/dev` | Build a plan or small task test-first, then review it | `/dev docs/plans/<plan>.md` |
| `/orchestrate-pr` | Take one planned PR from build to opened | `/orchestrate-pr <PR id>` |
| `/review-changes` | Review the changes you have now | `/review-changes` |
| `/board` | See or move work on the GitHub board | `/board` |
| `/update-kit` | Get the latest kit, or undo the last update | `/update-kit undo` |
| `/kit-help` | See this, or ask a question | `/kit-help why was my command refused?` |

**Good to know**
- The usual order is `/prd` → `/architect` → `/dev` or `/orchestrate-pr` → you merge. Small fixes can go
  straight to `/dev`.
- You don't need the commands to get the rules: `CLAUDE.md` applies to every session. Edit it to change them.
- Claude asks before committing, and never merges.
- Some actions are refused on purpose: reading secrets, force pushes, skipping hooks, reading very large files
  whole. The message says what to do instead.
- The kit version is in `.claude/kit.json`. Updates only happen when you run `/update-kit`, and
  `/update-kit undo` reverts the last one.
- Full guide: https://github.com/imagh/claude-project-starter-kit/blob/main/docs/GUIDE.md

$ARGUMENTS
