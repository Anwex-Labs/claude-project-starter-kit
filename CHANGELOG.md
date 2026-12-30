# Changelog

What changed in each version of the starter kit. Newest first. The GitHub releases are made from this file.

Each new version has the four parts below, written for someone whose project already uses the kit. Write
"- None." where there is nothing to say.

- **Added:** what they can do now, or what was fixed.
- **Behaviour changes:** what will act differently in a project that updates.
- **Action needed:** what they must do, or answer, when updating.
- **How to check:** how to see that it works.

How to update and revert is added to every GitHub release automatically (`tools/kit/changelog.py`).

## 1.8.1
### Added
- `/update-kit` uses a kit you have just downloaded instead of deleting it and downloading it again.
- For projects with no recorded version, the preview shows the text each answer was read from, and Claude asks
  you to confirm the uncertain ones. A missing answer comes with the rule that uses it.
- Reverting is easier to find: the `/` menu shows `/update-kit [undo]`, and every release and update PR says how.
- After writing, the update counts only files that changed, and says when it deletes the leftover `/setup-kit`
  command.
### Behaviour changes
- Plans cite requirement IDs the way your PRD writes them, not always as `R1` and `AC1.1`.
### Action needed
- None.
### How to check
- `CLAUDE.md` says to cite the PRD's IDs "as the PRD writes them".

## 1.8.0
### Added
- `/update-kit` moves a project to the latest kit. It shows a preview first, keeps your edits, and opens a PR.
- `/update-kit undo` brings back the version from before the last update and keeps later work.
### Behaviour changes
- None. Updates happen only when you run the command.
### Action needed
- Projects set up before 1.8.0: run the install command once, restart Claude Code, then run `/update-kit`. Check
  the answers it reads from your files, because your project has no record of them.
### How to check
- `.claude/kit.json` shows version 1.8.0, and `/kit-help` lists `/update-kit`.

## 1.7.2
### Added
- Setup records the kit version, your modules and your answers in `.claude/kit.json`, so that a later version
  can update the project.
### Behaviour changes
- None.
### Action needed
- None.
### How to check
- After a new setup, `.claude/kit.json` exists. Projects set up earlier don't have it.

## 1.7.1
### Added
- Release notes for every version, in this file and on the GitHub release.
### Behaviour changes
- None. Nothing that projects receive changed.
### Action needed
- None.
### How to check
- The GitHub release for 1.7.1 shows these notes.

## 1.7.0
### Added
- `/kit-help`: the commands this project has, how to use them, and the next step.
- A full user guide (`docs/GUIDE.md` in the kit).
### Behaviour changes
- None.
### Action needed
- None.
### How to check
- Run `/kit-help`.

## 1.6.0
### Added
- `/prd` writes the product requirements with you, or converts a document you have. Setup starts with it and
  takes its answers from it.
- `/setup-kit add <module>` adds a module you left out.
### Behaviour changes
- The architect reads the PRD requirements a plan touches and cites their IDs (`R1`, `AC1.1`).
- When the PRD changes, `/prd` shows which rules no longer match and updates the ones you approve.
### Action needed
- None. A PRD in another format still works; run `/prd` to convert it.
### How to check
- Run `/prd`.

## 1.5.0
### Added
- A quick setup (one round of questions) and `/setup-kit` to start it.
- Each new version of the kit is released automatically.
### Behaviour changes
- The guard refuses force pushes, `--no-verify` and `git add --force` wherever the flag is in the command, not
  only at the start. `git push --force-with-lease` is allowed.
### Action needed
- None.
### How to check
- `python3 -I -m unittest discover -s tools/agent` passes.

## 1.4.0
- **Issue codes.** Every issue, step and branch is named `<PREFIX>-<slice letter><step>` (`ABC-A2`, with
  `ABC-M` for maintenance), and a bare issue number is never written. `docs/slices.md` says what each letter
  means, and SETUP.md Step 1.7 renames an existing repo's issues after the owner approves the table.

## 1.3.0
Four optional modules, chosen in the setup interview (SETUP.md Step 1.6):
- **github-tracking:** issues on a GitHub Project board as the single place for task state; agents file one
  issue per PR, move it Todo → In progress → In review, and file follow-ups as issues
  (`tools/github/board.py`, `/board`, issue forms).
- **versioning:** release-please per project (one or several in a repo), Conventional Commits, one merge
  method and never merge commits, and how to retarget stacked PRs.
- **graphify:** a code knowledge graph agents query before reading files, which the user installs; a
  session-start check asks them to when it's missing.
- **design-ui:** for any UI, the design system and a tested theme first, then every screen drawn on a Claude
  design canvas and approved before it's planned or built (`/design`, `docs/design/`).

## 1.2.0
- The one-call test runner, the per-PR usage report, phased builds, a Sonnet-tier orchestrator and the digest
  split.

## 1.1.0
- The usage budget, per-PR model tiers, `/orchestrate-pr`, the learnings digest and the usage guard.

## 1.0.0
- First release: the constitution, three role agents, commands, templates and guardrails.
