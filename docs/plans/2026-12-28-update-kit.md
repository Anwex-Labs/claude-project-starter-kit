# Plan: update, undo and release notes for projects that use the kit

| Field       | Value |
|-------------|-------|
| Date        | 2026-12-28 |
| Author      | Claude (main session), from the owner's decisions |
| Status      | Approved |
| Related ACs | None: the kit has no PRD |
| Plan owner  | Repo owner |

The kit's own repo has no issue codes, so the PRs below are numbered 1 to 4.

---

## 1. Requirement

A project set up from the kit can't get a newer version. Setup records nothing, and running it again would
undo the project's own edits. Release notes are a list of PR titles, and nothing keeps them complete.

**Done means:**
- `/update-kit` brings a project to the latest version and keeps its values, rules and deletions.
- The user sees what will behave differently first, and can skip files or cancel.
- `/update-kit undo` restores the last installed version, and keeps work done since.
- Projects set up before versions were recorded can catch up.
- Every change that reaches projects ships with release notes, checked on the PR.

**Out of scope:** automatic or scheduled updates; updating several projects at once; installing graphify or
other tools; changing GitHub settings.

## 2. Current state

- `SETUP.md` copies the files, fills the placeholders by hand and deletes `.starter-kit/`.
- `install.sh` downloads the kit into `.starter-kit/`.
- `.github/workflows/kit-release.yml` releases the version in `README.md` with generated notes.
- `README.md` holds "What's new" by hand.

## 3. Design & decision

**A script does the mechanical work; the agent decides only what needs judgement.** An agent asked to "merge
the new version" can drop a rule without noticing.

- **`tools/kit/` stays in the kit.** The project gets only the thin `/update-kit` command, which downloads the
  latest kit and runs *its* script, so an old project never updates with old logic.
- **`tools/kit/manifest.json`** says which files are the kit's own, which become the project's content (never
  updated), and which belong to a module.
- **`.claude/kit.json`** in the project records `version`, `modules` and `values` (the placeholder answers).
  It holds no secrets. The answers are filled into both the old and new kit before comparing, so a project
  name isn't a conflict.
- **Three-way merge:** old kit, new kit, project's file, with `git merge-file`. JSON is merged by entry,
  because two lists that both grew at the end always conflict as text.
- **Staging:** results are built in `.starter-kit/update/`. The project is written only after every check
  passes, so it never has a half-merged `settings.json`, which would switch the safety rules off.
- **Backup is git.** A file that would change must be committed first. Each update is one commit.
- **Undo is the same merge**, from the update commit back to its parent, so later edits are kept and overlaps
  are reported.
- **Catch-up:** with no recorded version, each file is compared with every released version and the closest
  one is its base. Values are read from the project's files.
- **`CHANGELOG.md` is the one source of release notes:** the GitHub release, the update preview and the README
  use it.

No new abstraction: plain functions, Python standard library only.

## 4. Data model & schema

```json
{"version": "1.8.0", "modules": ["graphify"], "values": {"PROJECT_NAME": "Widget"}, "updated_from": "1.7.0"}
```
`updated_from` is written only by an update, which is how undo tells an update from the original setup.

## 5. Flows

1. `/update-kit` downloads the latest kit → `update.py plan` downloads the old one, merges into staging and
   prints the preview → the user accepts, skips or cancels.
2. The agent resolves conflicts in staging → `update.py verify` → `update.py apply` makes a branch, writes and
   stages the files and runs the tools' tests, putting everything back if they fail.
3. The agent commits and opens a PR, once the user agrees.
4. `/update-kit undo` → `update.py undo` → the same steps from 2.

## 6. Implementation steps (TDD-ordered)

1. **Release notes.** Red: a missing section, a missing part, an unraised version and a complete entry. Green:
   `tools/kit/changelog.py` (`notes`, `check`), the manifest, `CHANGELOG.md`, the PR workflow and the release
   workflow.
2. **The record.** Red: unknown module, unknown or missing value, wrong version. Green: `tools/kit/record.py`,
   and the setup steps that write and check `.claude/kit.json`.
3. **The updater.** Red: each file case in section 7. Green: `tools/kit/update.py`.
4. **The command.** `/update-kit`, `install.sh`, guide, README, `/kit-help`; then the trial in section 11.

### PR breakdown (incremental — required)

| PR | Scope | Target | Depends on | Tier | Why it's independently reviewable |
|----|-------|--------|------------|------|-----------------------------------|
| 1 | Step 1 | `main` | — | T1 | Release notes only; useful alone |
| 2 | Step 2 | PR 1's branch | 1 | T1 | Setup records the version; nothing reads it yet |
| 3 | Step 3 | PR 2's branch | 2 | T2 untrusted input, tricky tests | The script and its tests; no command uses it yet |
| 4 | Step 4 | PR 3's branch | 3 | T1 | The command and docs |

## 7. Test plan

Python `unittest`, with real git repos in temporary folders. Only the download is replaced.
- **Files:** never edited, edited, filled in, new, deleted by the project, removed by the kit, declined
  module, project content, skipped, untracked, uncommitted, ignored by git.
- **Checks catch:** a planted conflict marker, a dropped deny rule, a leftover placeholder, invalid JSON.
- **Safety:** nothing is written before `apply`; a failing tool test puts everything back.
- **Undo:** the originals come back byte for byte, later commits survive, overlapping edits are reported, the
  original setup is never undone.

## 8. Security considerations

- Downloads come only from the kit's repo, over HTTPS, at a version tag checked against `X.Y.Z`.
- Paths from the download can't leave the project; links in it are ignored.
- A deny rule that the project has can't disappear, unless the kit itself removed it.
- `.claude/` is protected: the command says what will be written and gets the user's OK before `apply`.
- `.claude/kit.json` must never hold secrets; the values are names, paths and stack choices.

## 9. Documentation updates

`tools/kit/README.md`, `SETUP.md`, `docs/GUIDE.md`, `README.md`, `CHANGELOG.md`, `/kit-help`.

## 10. Risks & mitigations

| Risk | Impact | Mitigation |
|------|--------|------------|
| A merge is clean but wrong | A rule changes unnoticed | Project lines that disappear are listed in the PR |
| Catch-up picks the wrong base | Extra conflicts or a missed change | Preview says how each base was found; tested on a real project's copy |
| Extra commits on the update PR | Undo covers only the update commit | The command says to keep it to one commit |

## 11. Rollout & verification

On a throwaway copy of a real project: update, add unrelated commits, undo, and compare every kit file with
the original. Plant a conflict and a dropped rule and see both refused.

## 12. Open questions

None — no blocking open questions.
