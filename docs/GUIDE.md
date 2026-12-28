# Using the starter kit

The detailed guide. For the short version, see the [README](../README.md#quick-start). Inside a project,
`/kit-help` shows the commands that project has and what to do next.

- [How work flows](#how-work-flows)
- [Set up a project](#set-up-a-project)
- [Update the kit](#update-the-kit)
- [Commands](#commands)
- [What happens without a command](#what-happens-without-a-command)
- [What gets refused, and why](#what-gets-refused-and-why)
- [Optional modules](#optional-modules)
- [Make it yours](#make-it-yours)
- [Tools you can run yourself](#tools-you-can-run-yourself)
- [Problems and fixes](#problems-and-fixes)

## How work flows

```
/prd  →  /architect  →  /dev or /orchestrate-pr  →  you review and merge
what     plan           build, test, review
```

- **Small fix?** Go straight to `/dev`, or just ask Claude. The rules still apply.
- **Has screens?** With the `design-ui` module, run `/design` before `/architect`.
- **You stay in charge.** Claude asks before committing, and only a person merges.

## Set up a project

1. In the root of your git repo (new or existing), run the [install command](../README.md#quick-start). It
   adds a `.starter-kit/` folder and the `/setup-kit` and `/update-kit` commands, and overwrites nothing.
2. Open Claude Code there and run one of these:

   | Command | What you get |
   |---|---|
   | `/setup-kit quick` | One round of questions and recommended defaults for the rest, listed at the end |
   | `/setup-kit full` | You decide every detail |
   | `/setup-kit add <module>` | Adds an [optional module](#optional-modules) to a project that is already set up |

3. The first question is about your PRD (a description of what you're building): give Claude the one you
   have, write one together, or skip it.
4. Approve the prompts to write `.claude/` and `.pre-commit-config.yaml`; setup can't finish without them.
5. Check the changes, let Claude commit them, then restart Claude Code and run `/kit-help`.

Setup asks before removing its own files at the end. The full steps are in [SETUP.md](../SETUP.md).

## Update the kit

Updates never happen by themselves. Run `/update-kit` when you want one.

1. Claude downloads the latest kit and shows a preview: what's new, what will behave differently, and which
   files change. Nothing in your project has changed yet.
2. You choose: update, leave some files as they are, or cancel.
3. If you and the kit changed the same lines, Claude asks which to keep.
4. It checks the result, writes it on a new branch, and opens a PR for you to merge. Restart Claude Code after
   merging.

| Your file | What happens |
|---|---|
| Never edited | Replaced with the new version |
| Edited, or filled in at setup | Only the kit's changes are added; yours stay |
| Deleted by you | Stays deleted |
| Your own content: PRD, plans, learnings, slices | Never touched |

**It stops instead of guessing** if a file has uncommitted changes, a conflict is unresolved, one of your
safety rules would be lost, or a tool's test fails. If a test fails, it puts everything back.

### Go back
- **Before merging:** close the PR.
- **After merging:** run `/update-kit undo`. It opens a PR that reverses only the update. Work done since stays,
  and Claude asks if you've changed the same lines. Keep the update as one commit, because undo reverses that commit.
- **Only one thing bothers you?** Leave that file out in the preview, or edit it afterwards. The next update
  keeps your edit.

### Projects set up before 1.8.0
They have no `/update-kit` and no record of their version. Run the [install command](../README.md#quick-start)
once, restart Claude Code, then run `/update-kit`. It compares your files with every release to find your
version, and shows the answers it read from them (project name, test tool and so on) for you to correct. If you
have rewritten some of the kit's tools, leave those files out.

## Commands

### `/kit-help`
Shows this project's commands and the next step. Ask it a question too:
`/kit-help why was my command refused?`

### `/update-kit`
Moves the project to the latest kit, or back with `/update-kit undo`. See [Update the kit](#update-the-kit).

### `/prd`
Writes the product requirements with you, in `docs/product/`.
- **Start from an idea:** `/prd a bookmark manager with tags`
- **Start from a document:** `/prd docs/old-spec.md`, or paste the text after the command.
- **Update it:** `/prd` on its own. It then shows which project rules no longer match and changes only the
  ones you approve.

Each requirement gets an ID (`R1`) with results a test can check (`AC1.1`). Plans, tests and issues use
these IDs. Anything undecided is listed as an open question.

### `/design` (`design-ui` module)
Draws the screens a feature needs on a Claude design canvas, with every state (empty, loading, error), for
you to approve before they are built. Example: `/design search`.

### `/architect`
Turns a requirement, feature or fix into a plan in `docs/plans/`: the steps in test-first order, the docs to
update, and a split into small PRs. It writes no application code. Examples: `/architect R1`,
`/architect add password reset`. Read the plan and answer its open questions before building.

### `/dev`
Builds a plan or a small task test-first, then has a separate agent review the result. It doesn't commit
unless you ask. Examples: `/dev docs/plans/<plan>.md`, `/dev fix the crash on an empty search`.

### `/orchestrate-pr`
Takes **one** PR from a plan all the way: builds it in phases, reviews it, runs all the tests, asks you, then
commits, pushes and opens the PR. Example: `/orchestrate-pr ABC-A2`; with no ID it takes the next one. It
needs a GitHub repo and the `gh` tool. Start a new session for each PR, which keeps token use down.

**`/dev` or `/orchestrate-pr`?** Use `/dev` for small work or to stay hands-on, and `/orchestrate-pr` to
work through a plan with several PRs.

### `/review-changes`
Reviews your current changes for bugs, weak tests, missing docs and security problems. It reports and
changes nothing. It also works on code you wrote yourself.

### `/board` (`github-tracking` module)
Shows what's in progress, in review and next on the GitHub board, or changes it: `/board move 12 to In review`.

## What happens without a command

- **The rules load in every session** from `CLAUDE.md`: tests first, docs kept current, security checks and
  small PRs.
- **Three agents share the work:** the architect plans, the developer builds, the reviewer checks.
- **Risk sets the review.** The plan gives each PR a tier from T0 (mechanical) to T3 (high-risk, such as login
  or payments). T3 gets a fresh reviewer on a stronger model.
- **Git hooks check your work**, once `pre-commit` is installed: secrets and formatting on commit, all tests on
  push.
- **Lessons are kept** in `docs/learnings/`, so later sessions don't repeat mistakes.

## What gets refused, and why

| Refused | Why | Instead |
|---|---|---|
| Reading or writing secrets (`.env`, keys, `secrets/`) | They could leak | Use `*.example` files |
| `gh pr merge` | A person approves every merge | Merge it yourself |
| Force push | It can erase other people's work | `git push --force-with-lease` |
| `--no-verify`, `git add --force` | They skip the safety checks | Fix what the check reports |
| Deleting issues, labels, boards, releases or repos with `gh` | Hard to undo | Do it yourself |
| Reading a file over 48 KB whole | It uses up your limits | Claude reads the part it needs |
| Waiting with `sleep`; slow tests run directly (if listed) | Each check re-sends the whole session | Claude uses the test runner |

These apply to Claude, not to you in your own terminal. They prevent accidents, but they are not a complete
security boundary: also protect your main branch on GitHub.

## Optional modules

| Module | Choose it if | Adds |
|---|---|---|
| `github-tracking` | You want tasks tracked as GitHub issues | `/board`, issue forms, status updates by the agents |
| `versioning` | You publish releases | Version numbers, changelogs and release PRs |
| `graphify` | The codebase is large | A map of the code that Claude searches first; you install graphify |
| `design-ui` | It has screens | `/design`, and a design system before any UI |

Skipped one? Run the install command again, then `/setup-kit add <module>`.

## Make it yours

| To change | Edit |
|---|---|
| Any rule | `CLAUDE.md` |
| What the product must do | Run `/prd` |
| How an agent works, or its model | `.claude/agents/` |
| What Claude may not touch | `.claude/settings.json` |
| The full test command | `tools/agent/runner.json` |
| File size limit and slow commands | `tools/agent/guard.json` |
| Commit and push checks | `.pre-commit-config.yaml` |

Restart Claude Code after changing rules, agents or settings.

## Tools you can run yourself

```bash
python3 tools/agent/usage_report.py              # tokens used, per PR
python3 tools/agent/runner.py check . my-check   # the full test suite, with a short summary
python3 tools/github/board.py list               # the board (github-tracking module)
```

More in [tools/agent/README.md](../tools/agent/README.md).

## Problems and fixes

| Problem | Fix |
|---|---|
| A command isn't listed | Restart Claude Code in the project's root |
| `/update-kit` says files can't be changed safely | Commit or move the files it names, then run it again |
| Install says `.starter-kit already exists` | Delete that folder and run it again |
| Install says to run it in the root of a git repo | Go to the project's root; for a new project, run `git init` first |
| Setup stopped at `.claude/` | Tell Claude to retry, and approve the prompt |
| A push fails with "no full_check" | Put your test command in `tools/agent/runner.json` |
| `/architect` reports a missing requirement | Run `/prd` to settle it |
| You keep hitting usage limits | Use one session per PR, and check `usage_report.py` |
| Windows | Install from Git Bash |
