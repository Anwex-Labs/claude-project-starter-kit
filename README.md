# Claude Project Starter Kit

**Version 1.7.0** · [What's new](#whats-new)

Give any repo, new or existing, a working engineering process that Claude Code follows by itself: it
plans first, writes tests first, reviews its own work, keeps the docs current and ships small PRs.

## Quick start

You need [Claude Code](https://code.claude.com/docs), `git` and Python 3.9+.

**1. In your repo's root, run:**

```bash
curl -fsSL https://raw.githubusercontent.com/Anwex-Labs/claude-project-starter-kit/main/install.sh | sh
```

It only adds a `.starter-kit/` folder and the `/setup-kit` command ([read the script](install.sh)).

**2. Open Claude Code there and run:**

```
/setup-kit quick
```

Claude first asks whether you have a PRD (a description of what you're building). Give it yours, or let
Claude write one with you in a short interview. You can also skip it and run `/prd` later.

Then Claude reads your repo, asks one short round of questions, and shows you the changes before committing.
Allow about 10 minutes after the PRD, most of it Claude working. Claude Code protects `.claude/` and
`.pre-commit-config.yaml`, so it asks before writing them: approve those, or setup can't finish.
It never overwrites a file you already have without asking. To decide every detail yourself, run
`/setup-kit` without `quick`.

**3. Restart Claude Code and run `/kit-help`.** It shows your commands and what to do next.

<details>
<summary>Didn't work, or using Windows?</summary>

- **Windows:** run step 1 in Git Bash.
- **`/setup-kit` isn't listed:** restart Claude Code, or say "Follow .starter-kit/SETUP.md to set up this
  repo. Use quick setup."
- **By hand:** unzip the [latest release](https://github.com/Anwex-Labs/claude-project-starter-kit/releases/latest)
  so that its files sit directly in `.starter-kit/`, then say the same sentence.
- **You cloned the kit itself** to start a project: skip step 1.

</details>

## Everyday use

`/prd` → `/architect` → `/dev` or `/orchestrate-pr` → you review and merge.

| Command | Use it to |
|---|---|
| `/kit-help` | See what you can do and what's next, or ask a question |
| `/prd` | Write or update what you're building |
| `/architect add password reset` | Turn a feature or fix into a plan |
| `/dev <plan or small task>` | Build it test-first, then review it |
| `/orchestrate-pr <PR id>` | Take one planned PR from build to opened |
| `/review-changes` | Review the changes you have now |
| `/design`, `/board` | Draw screens first; see the GitHub board (optional modules) |

Small fixes can go straight to `/dev`. Claude asks before committing and never merges.

**[Read the full guide](docs/GUIDE.md)**: every command with examples, what gets refused and why, optional
modules, customising, and fixes for common problems.

## What it gives your repo

- **A development constitution** (`CLAUDE.md`) — the non-negotiable rules for *how* code is
  built, loaded into every Claude Code session automatically:
  - **Strict TDD** (Red → Green → Refactor; meaningful tests; a coverage floor).
  - **Mandatory documentation** across defined surfaces (inline, module READMEs, feature
    docs, architecture, learnings).
  - **Security built in** (secrets hygiene, protected paths, untrusted-input validation,
    parameterised queries, dependency vetting).
  - **A modular architecture** with a layered flow and an explicit **abstraction bar**
    (interfaces only at real swap boundaries — no gratuitous indirection).
  - **Small, atomic commits & small, incremental PRs**, with a base-feature-branch model for
    larger work.
  - **A cost-aware model policy with per-PR tiers**: the plan gives each PR a tier (T0
    mechanical to T3 high-risk), which picks the developers' effort and the review. The premium
    model plans and reviews high-risk work; Sonnet orchestrates and builds.
  - **A usage budget**:
    - agents read narrowly, using a learnings digest and docs read by section;
    - developers self-review against past findings before handing back;
    - mutation evidence scales with risk;
    - each session runs one PR.
- **Issue codes**: one naming rule for issues, plan steps and branches (CLAUDE.md §6).
- **Three role agents** (`.claude/agents/`): **architect** (plans), **senior-full-stack-dev**
  (implements under TDD), **code-reviewer** (verifies the diff + the rules). Plan → build →
  review, bracketed so quality holds while cost drops.
- **Scaffolding**:
  - a dated plan template, with a Tier column in the PR breakdown;
  - a PR template;
  - a `.claude/settings.json` guardrail set (deny secret/protected paths; block agent merges);
  - a pre-commit config template.
- **Agent tooling** (`tools/agent/`, tested, Python standard library only):
  - `guard.py`, a PreToolUse hook: refuses whole reads (or `cat`s) of big files, slow test commands
    run outside the runner, waiting with `sleep`, hand-written check stamps, and git commands that skip
    a safeguard;
  - `runner.py`: one call runs a test command detached, waits, and prints the counts and failing
    assertions; one call does a mutation and always restores the file; a passing full suite stamps the
    tree so the pre-push hook doesn't run it again;
  - `usage_report.py`: per-PR token use from the local Claude Code transcripts.
- **Optional modules** (SETUP.md Step 1.6), each marked `MODULE <name>: BEGIN/END` so a declined one
  comes out cleanly: `github-tracking`, `versioning`, `graphify`, `design-ui` (above).
- **`/orchestrate-pr`**: runs one PR end to end. It builds in phases with fresh developers at the PR's
  tier, reviews the result (a fresh premium reviewer for T3), verifies, hands the commits, push and PR
  to a fresh ship agent, reports the PR's usage, and ends the session.

## Files

```
CLAUDE.md                          # the development constitution (templatized)
install.sh                         # downloads the kit into .starter-kit/ (not copied into your repo)
SETUP.md                           # instantiation guide + placeholder reference + init interview
.claude/
  agents/
    architect.md                   # plans (model: opus, effort: xhigh)
    senior-full-stack-dev.md       # implements under TDD (model: sonnet, effort: xhigh)
    code-reviewer.md               # reviews the diff + the constitution (model: inherit; opus for T3)
  commands/                        # slash commands that invoke the agents (agents alone don't make one)
    setup-kit.md                   # /setup-kit      → starts the setup interview (removed after setup)
    kit-help.md                    # /kit-help       → commands, usage and the next step
    prd.md                         # /prd            → writes or updates the PRD with you
    architect.md                   # /architect      → forks to the architect subagent
    dev.md                         # /dev            → runs senior-full-stack-dev, then auto code-reviewer
    review-changes.md              # /review-changes → forks to the code-reviewer subagent
    orchestrate-pr.md              # /orchestrate-pr → one PR end to end at its tier, then end the session
  settings.json                    # guardrails: deny secret/protected paths; block `gh pr merge`; usage-guard hook
docs/
  GUIDE.md                         # the detailed user guide (not copied into your repo)
  product/_TEMPLATE.md             # PRD template: requirements and criteria with IDs
  slices.md                        # what each slice letter in an issue code means
  plans/_TEMPLATE.md               # dated per-task plan template (incl. incremental PR breakdown + tiers)
  learnings/README.md              # the learnings log
  learnings/DIGEST.md              # the standing rules agents read instead of the log (an index once split)
tools/
  agent/guard.py, guard.json       # PreToolUse usage guard + its config
  agent/runner.py, runner.json     # one-call test runs, mutations, the pre-push suite + its config
  agent/check-commits.sh           # the full suite on each commit of a PR
  agent/usage_report.py            # per-PR token use from the local transcripts
  agent/test_*.py                  # their tests
  agent/graphify_check.py          # (graphify) SessionStart check: ask the user to install graphify
  github/board.py, board.json      # (github-tracking) list/move issues on the project board + its tests
.claude/commands/board.md          # (github-tracking) /board → what is in progress, in review, next
.claude/commands/design.md         # (design-ui) /design → draw missing screens on the canvas first
docs/design/README.md              # (design-ui) index of the design canvas; system/ holds the design system's copy
.github/
  pull_request_template.md         # PR checklist mirroring the constitution
  ISSUE_TEMPLATE/                  # (github-tracking) task, bug and decision forms
  workflows/release-please.yml     # (versioning) one release PR per project
  workflows/kit-release.yml        # releases the kit itself (not copied into your repo)
release-please-config.json         # (versioning) the projects and their release types
.release-please-manifest.json      # (versioning) each project's current version
.graphifyignore                    # (graphify) generated code kept out of the graph
.pre-commit-config.yaml            # local gates: secret scan + lint/format (commit), tests + guard tests (push)
```

## Usage budget and model tiers

These come from measuring a real project on a Claude Pro plan, where sessions kept hitting usage
limits. **Most of a PR's usage was reading, then re-sending what was read**:
- **Re-sent context:** every tool call re-sends the agent's whole context. A developer that had read
  about 125k tokens of docs used about 290k tokens to build one PR, and about 320k more for a fix
  round of only 20 calls.
- **Repeated findings:** most review findings repeated earlier PRs' findings.
- **Lost rules:** rules pasted into briefs reached agents only when someone remembered to paste them.

What the kit does about it:
- **Rules live where Claude Code loads them by itself**, never only in a brief:
  - `CLAUDE.md` for every session;
  - each agent's file, which is its system prompt;
  - commands;
  - hooks for the rules that must not be forgotten.

  Agent files, commands and hooks load from the **session's** checkout, so they must be on the
  branch sessions start from.
- **Read narrowly.** `docs/learnings/DIGEST.md` keeps the standing rules short. Large docs are
  read by section. `guard.py` refuses whole reads over 48 KB.
- **Get the first hand-back clean.** The developer's agent file carries a self-review list built
  from past review findings. Grow it whenever a finding repeats.
- **Scale evidence to risk.** Mutation evidence is required for tests that guard validation,
  semantics, ordering, concurrency, persistence or logging, not for plain wiring.
- **Tiers.** The architect tiers each PR (T0–T3), and the tier picks the models. A diff touching
  risky paths bumps a tier; a Sonnet developer that misses the same item twice is escalated.
- **One session per PR** (`/orchestrate-pr`), so no context is carried between PRs.

Version 1.2.0 came from measuring the next two slices of the same project with `usage_report.py`:
- **Usage is context size times calls.** Developers reached 350–560k of context over 200–400 calls, and
  sessions waited for a 7-minute suite with 15–60 polls, each re-sending everything.
- **What changed:**
  - tests run through the runner, one call per run or mutation, with no polling;
  - each PR is built by fresh agents in phases (per layer; a UI step as state, screen, then snapshots;
    then docs);
  - fix rounds go to a fresh agent once the builder is large;
  - a fresh agent ships the PR;
  - the orchestrator runs on the Sonnet tier, with a fresh premium reviewer only for T3;
  - the digest is split so agents read only the parts their work touches.
- **Result on the origin project:** 37.6M tokens per PR before, 22.1M after (−41%), with polls from
  11–44 per PR to 0–7. UI PRs and the orchestrator were the next targets, which the Sonnet orchestrator
  and the ship agent address.
- **Faster PRs spend the saving.** Usage per day stayed about the same because more PRs fit in a day.
  A weekly limit caps PRs per week, so per-PR cost is the lever.

## Design notes

- **The rules are generic; you make them specific.** Roles, TDD, docs, security, the
  abstraction bar, commit/PR sizing, and the model policy are universal. Your **project name,
  tech stack, module names, domain invariants, test commands, and coverage floor** are
  placeholders you fill at setup.
- **Adapt, don't fight it.** Some rules (e.g. a domain-safety invariant) are examples to
  rewrite for your domain, or delete. SETUP.md flags every such point.
- **Greenfield *or* existing repo.** The process discipline (TDD, docs, security, sizing,
  workflow, model policy) is universal and fits any codebase as-is. The architecture is an
  **opinionated default** (a layered modular monolith) you **adapt** at setup — SETUP.md's
  *Greenfield vs. existing project* step inventories an existing repo's real structure/stack/
  conventions and adapts the constitution to them (merging with, never clobbering, any existing
  `CLAUDE.md`/config). So it works on arbitrary layouts — but it is not a no-op drop-in for an
  existing repo; expect a short adaptation pass, not a blind copy.
- **Provenance.** This kit generalizes a working setup; nothing in it is tied to the origin
  project once the placeholders are filled.

## What's new

Version 1.7.0 adds **`/kit-help`**: the commands this project has, how to use them, and the next step. The
[full guide](docs/GUIDE.md) covers each one in detail.

Version 1.6.0 adds **`/prd`**, which writes the product requirements with you, or converts a document you
have. Setup starts with it and takes its answers from it. When the PRD changes later, `/prd` shows which
rules no longer match and updates the ones you approve. `/setup-kit add <module>` adds a module you left out.

Version 1.5.0 adds a **quick setup** (one round of questions) and **`/setup-kit`** to start it. The guard now
refuses force pushes, `--no-verify` and `git add --force` wherever the flag is, the setup checks cover
every template file, and each new version of the kit is released automatically (see *Releasing the kit*).

Version 1.4.0 added **issue codes**. Every issue, step and branch is named
`<PREFIX>-<slice letter><step>` (`ABC-A2`, with `ABC-M` for maintenance), and a bare issue number is never
written. `docs/slices.md` says what each letter means, and SETUP.md Step 1.7 renames an existing repo's
issues after the owner approves the table.

Version 1.3.0 added four **optional modules**, chosen in the setup interview (SETUP.md Step 1.6):
- **github-tracking** — issues on a GitHub Project board as the single place for task state; agents
  file one issue per PR, move it Todo → In progress → In review, and file follow-ups as issues
  (`tools/github/board.py`, `/board`, issue forms);
- **versioning** — release-please per project (one or several in a repo), Conventional Commits, one
  merge method and never merge commits, and how to retarget stacked PRs;
- **graphify** — a code knowledge graph agents query before reading files, which the user installs;
  a session-start check asks them to when it's missing;
- **design-ui** — for any UI: the design system and a tested theme first, then every screen drawn on a
  Claude design canvas and approved before it's planned or built (`/design`, `docs/design/`).

Version 1.2.0 added the one-call test runner, the per-PR usage report, phased builds, a Sonnet-tier
orchestrator and the digest split; 1.1.0 the usage budget, per-PR model tiers, `/orchestrate-pr`, the
learnings digest and the usage guard. See *Usage budget and model tiers* above.

## Releasing the kit

Raise the version at the top of this README in your PR (minor for a feature, patch for a fix). When it
merges into `main`, `.github/workflows/kit-release.yml` tags `vX.Y.Z` and publishes the release, with notes
from the merged PRs. A merge that leaves the version alone releases nothing.

## License

MIT — see [`LICENSE`](LICENSE). Use it, fork it, adapt it freely.
