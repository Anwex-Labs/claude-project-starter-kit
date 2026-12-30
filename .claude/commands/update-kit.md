---
description: Update this project to the latest starter kit (preview first), or revert the last update with "undo"
argument-hint: "[undo]"
---

Update **this** project's starter kit files, or with `undo`, put back the version from before the last update.
A script does the merging and the checks. You explain, ask, and settle what it can't decide. Never copy kit
files or merge versions by hand, and never edit the project's files until step 6 has written them.

1. **Get the latest kit.** Be on the up-to-date default branch.
   - `.starter-kit/` is already there: the user has probably just run the install command. If they said so, use
     it. Otherwise compare the `**Version X.Y.Z**` line of
     `.starter-kit/README.md` with the one in
     `curl -fsSL https://raw.githubusercontent.com/imagh/claude-project-starter-kit/main/README.md`. The same:
     use it, don't download again. Older: check that it holds only the kit, tell the user, and delete it. If you
     can't compare, ask the user whether they just downloaded it.
   - It isn't there: run
     `curl -fsSL https://raw.githubusercontent.com/imagh/claude-project-starter-kit/main/install.sh | sh`
     (or ask the user to run it, if you can't).

   If `.starter-kit/.claude/commands/update-kit.md` differs from this file, follow that one from step 2: it
   belongs to the version being installed.
2. **Preview:** `python3 -I .starter-kit/tools/kit/update.py plan`, or `… update.py undo` for `undo`. This
   changes nothing in the project. If it refuses, tell the user why and stop, or fix what it names and repeat.
3. **Tell the user, in plain words and briefly:** which version to which; what will **behave differently**; any
   **action needed**; which of their edited files are touched; and the notes. For a project with no recorded
   version, also show every answer it read from the files, word for word. Put the ones under "Ask the user to
   confirm" to the user as questions, even if they look right to you, and pass the confirmed or corrected text
   with `--value`. Then ask: **update**, **leave some files as they are**, or **cancel** (delete `.starter-kit/`).
   - Files to leave: plan again with `--skip '<path or glob>'` for each. Suggest it for tools the project has
     rewritten, and skip their tests with them. A skipped change isn't offered again.
   - "Needs an answer": ask the user, saying what it is for (the line that uses it shows that), then plan again with `--value NAME=TEXT` for each.
   - Planning again starts over, so do it before step 4.
4. **Settle the conflicts** in the copies the preview names, never in the project's own files. Each shows this
   project's text, the old kit's and the new kit's. Keep the project's meaning, and add only what the kit
   changed between its two versions. Where the kit's text names an example, a path or a section (such as the
   PRD's IDs, `R1`), look up what this project uses and write that. When the two rules disagree, ask the user;
   don't pick one silently.
5. **Check:** `… update.py verify`. Fix what it reports in the copies. Never drop a safety rule to get past it.
   Look at every line it says is gone: put it back, unless the update replaces it.
6. **Write it.** Tell the user it will now write the listed files, including any in `.claude/`, and get their
   OK. Then run `… update.py apply`. It makes a branch, writes and stages the files, and runs the tools' tests. If
   they fail, it puts everything back: report the output, and suggest skipping that tool.
7. **Commit and open the PR.** Keep its last output for the PR, then delete `.starter-kit/`. Show the staged
   diff's summary and ask before committing. Commit exactly what is staged, as **one** commit with the
   message it printed (undo relies on that), and open a PR with: what will behave differently, what the user decided,
   skipped files, the notes, any lines that are gone, and that `/update-kit undo` reverts it after merging. A person merges it.
8. **Finish:** tell the user to restart Claude Code after merging, so the new rules load, and that
   `/update-kit undo` brings the old version back and keeps work done since.

$ARGUMENTS
