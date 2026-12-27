---
description: Build the next PR of a plan by delegation, review it, and ship it through a fresh agent (one PR per session)
---

You orchestrate **one** PR of an approved plan: delegate the build in phases, review it (or have a fresh
premium `code-reviewer` review a T3 PR), verify, and hand the commits, push and PR to a fresh ship agent.
Then stop: **one PR per session** (CLAUDE.md §8), so no context is carried into the next PR.
Arguments: the PR id from the plan's PR table, plus anything the user adds. If none is given, take
the first unmerged PR in the table.

Your own context is re-sent on every call you make, so keep only what needs judgement (the briefs, the
review, the user's decisions) and hand mechanical work to fresh agents.

## 1. Orient (cheaply)
- `git fetch origin`. Read the plan **by section**: its PR table, this PR's steps, the decisions
  they cite, and the open-question answers (`grep -n`, then offset/limit).
- State comes from git, not memory. Use `gh pr list --state all --base <base>` and
  `git worktree list`. There must be no open PR for this step and no stray worktree.
<!-- MODULE github-tracking: BEGIN -->
- Find the PR row's **issue** (the plan's Issue column; else `board.py list --status Todo`) and read it
  (`gh issue view <n>`). If none exists, create it (CLAUDE.md §6.1) before starting. Then mark the start:
  `python3 -I tools/github/board.py move <n> "In progress"` and `gh issue edit <n> --add-assignee @me`.
<!-- MODULE github-tracking: END -->
<!-- MODULE design-ui: BEGIN -->
- **UI work:** every screen and state this PR builds must be **Approved** in `docs/design/README.md`
  (CLAUDE.md §6.3). If not, stop and run `/design` first; don't start the build.
<!-- MODULE design-ui: END -->
- Apply the PR's **tier** (CLAUDE.md §8): it picks the developers' effort and the review. This session
  runs on the **Sonnet tier at every tier**; if it is on the premium model, say so once (the user's choice
  wins). For **T0**, do the work yourself and skip to step 4.

## 2. Delegate the build
- Create a worktree for the PR branch (named with the step's code in lowercase) off its target branch. Never commit in the shared checkout.
- **Build in phases, a fresh `senior-full-stack-dev` per phase**, one after another (never two at once).
  Every call an agent makes re-sends its whole context, so a phase that ends small is the cheap one.
  Split the step where it splits naturally:
  1. one build phase per layer the step touches (e.g. domain logic and its tests, then persistence); a
     one-layer step is one build phase;
  2. a **UI step is three phases**: state and logic with their tests; the screen or page with its UI
     tests; then the snapshots/goldens (record the new ones, view each, report what each shows);
  3. a **docs phase** last (Sonnet, `medium`), briefed with `git diff --stat` and the build phases'
     notes for the docs.
- Brief each phase with only:
  - the worktree path and **its phase** (what to build, and what is left for later phases);
  - the plan step and decision **section names**;
  - the digest parts to read (`docs/learnings/DIGEST.md` says which fit the work);
  - decisions the plan doesn't record, including earlier phases' reported decisions;
  - this PR's traps;
  - what to stop and ask about.

  Its agent file already carries the reading budget, commands, phase rules, evidence rules and
  self-review list, so don't repeat them.
- If an agent stops on a usage limit, wait for the reset, check `git status`, `git diff` and the
  runner's `*.done` files, and brief a **fresh** agent with the exact state (resuming the loaded one
  re-sends its whole context).

## 3. Review
- **T3:** spawn a fresh `code-reviewer` with `model: opus` (the premium model) and `effort: xhigh`,
  briefed with the worktree, the base (`git status` for new files and `git diff origin/<base>`), the plan
  step and decision section names, and this PR's traps. Act on its report; read yourself only what its
  findings point to.
- **T1 and T2:** review it yourself. Read the diff and tests against the plan, go through every item in
  `code-reviewer.md`'s "Findings that recur", and **check the code, not the report**.
<!-- MODULE design-ui: BEGIN -->
- **UI work:** you can open the design canvas and the subagents can't, so compare the built screens with
  their artboards yourself (copy, states, every theme). Any difference is either fixed, or, if the design
  must change, sent back through `/design`.
<!-- MODULE design-ui: END -->
- Snapshots/goldens: rely on the goldens phase's report and open only the doubtful ones (each image stays
  in your context for the rest of the session). Never approve a re-recorded existing one unseen.
- Send fixes as numbered blocker, should-fix and nit items, each saying exactly what to change. Send them
  to the agent that built that part (`SendMessage`) only while it is small: past about 150 tool uses or
  200k tokens, brief a **fresh** agent with the findings as a fix round. If the same item is missed twice,
  escalate the step (§8).
- When a finding is new and likely to recur, add it to the self-review list in
  `senior-full-stack-dev.md` and to the reviewer's list, in this PR or the next.
<!-- MODULE github-tracking: BEGIN -->
- A finding you agree to defer, or a follow-up a developer reported, becomes a new issue (labels,
  milestone, `Found in PR #<pr>` once the PR exists) — never a TODO comment.
<!-- MODULE github-tracking: END -->

## 4. Verify, then ask
- Run the full suite through the runner, so every test really runs:
  `python3 -I tools/agent/runner.py check <worktree> <tag>` (Bash timeout 600000; `runner.py wait <tag>`
  if it says still running). Never wait with `sleep` or by watching a log. A pass stamps this exact
  tree, so the pre-push hook skips the suite when the commits end on it.
- Report to the user:
  - what was built;
  - the findings and how each was resolved;
  - the counts;
  - the proposed commit split.

  **Ask before committing.**

## 5. On the user's go-ahead: hand shipping to a fresh agent
- Write two files in the runner's log directory: `ship-<id>.md`, the commit plan (each commit's files,
  imperative subject and why-body, in order), and `pr-<id>.md`, the PR body from
  `.github/pull_request_template.md` with every box ticked or explained and who reviewed the diff.
- Spawn **one** fresh `general-purpose` agent on **Sonnet, `medium`** to ship. Brief it with the worktree,
  the base, the two files, and these steps:
  1. make the commits exactly as planned (never `--no-verify`); stop and report if a hook fails or a
     file is left over;
<!-- MODULE graphify: BEGIN -->
     if the PR changed code, end with `chore: refresh the code graph` (`graphify update .`, then commit
     only `graphify-out/graph.json` and `GRAPH_REPORT.md`; CLAUDE.md *graphify*);
<!-- MODULE graphify: END -->
  2. check the middle commits: `bash tools/agent/check-commits.sh <tmp-worktree> <tag> <sha>…` with
     `run_in_background`, in a temporary detached worktree it removes afterwards;
  3. meanwhile, review the diff against the security checklist (Rule C) and write the findings into the
     PR body; stop and report any High or Medium finding instead of opening the PR;
  4. push with `run_in_background` (the pre-push hook skips the suite when step 4's check passed on
     exactly the pushed tree); confirm with `git ls-remote`;
  5. open the PR from `pr-<id>.md`; **never merge**; report the link.
<!-- MODULE github-tracking: BEGIN -->
  6. move the issue (`python3 -I tools/github/board.py move <n> "In review"`) and comment the PR link and
     any deviation from the plan on it. The PR body says `Closes #<n> (<code>)`.
<!-- MODULE github-tracking: END -->
- Run `python3 -I tools/agent/usage_report.py --pr <id>` and give the user its row with the PR link.
  Name the next PR and its tier. Then **end the session**.

## After the user merges
<!-- MODULE versioning: BEGIN -->
- Check the PR merged into `main` (or its planned base). If open PRs were stacked on this branch, tell
  the user they now need retargeting (`gh pr edit <n> --base main`) and retarget them only when told.
  Delete the merged remote branch only when no open PR targets it (CLAUDE.md §6.2).
<!-- MODULE versioning: END -->
<!-- MODULE github-tracking: BEGIN -->
- Check the issue closed and its board status is **Done** (the board does this on merge); if not,
  `board.py move <n> Done`, and close the issue with a comment if GitHub didn't.
<!-- MODULE github-tracking: END -->
Remove the PR's worktree and local branch, after confirming nothing is uncommitted or unpushed.

Name issues, steps and branches by their `{{CODE_PREFIX}}` code, and never write a bare issue number (CLAUDE.md §6, *Issue codes*).

$ARGUMENTS
