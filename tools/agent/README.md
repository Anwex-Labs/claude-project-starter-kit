# tools/agent

## Purpose
Keeps Claude Code sessions and agents within a usage budget (CLAUDE.md §8). Every tool call re-sends an
agent's whole context, so these tools stop the habits that add context or calls for nothing (whole reads
of big files, waiting by polling), turn multi-call routines into one call, and measure what each PR cost.

## Responsibilities & boundaries
- `guard.py`: a PreToolUse hook, wired in `.claude/settings.json` for `Read` and `Bash`. It refuses:
  - a whole read of a text file over `max_whole_read_bytes` (48 KB by default), by Read without
    offset/limit or by a `cat` that is neither piped nor redirected;
  - a slow test command (a `runner_only` pattern) run directly, in the foreground or the background; a
    command that invokes `runner.py` is allowed, though its arguments name the test command;
  - a foreground `sleep` of `min_refused_sleep_seconds` (5) or more;
  - a Bash command that can write a `check-passed` stamp: one that names a stamp path and has a writing
    program among its words (`touch`, `cp`, `tee`, `python3`, a shell…, also behind `timeout` or
    `find -exec`) or a redirection into it, or any write after a `cd` or assignment that names the
    folder. `ls`, `grep` or a `gh … --body` that only names it is allowed;
  - a git command that skips a safeguard, wherever the flag is: a force push (`--force`, `-f`, `+ref`),
    `--no-verify` on a commit or push (or `git commit -n`), or `git add --force`. The deny rules in
    `.claude/settings.json` match only the start of a command. `--force-with-lease` is allowed.

  The Bash rules look at each simple command of the line. The splitter doesn't split inside quotes
  (`'…'`, `"…"`, `$'…'`) or comments, and keeps heredoc bodies as text. It also splits every script
  the line runs from a string: a `bash -c` / `sh -c` / `eval` argument (past shell options and
  wrappers such as `timeout 600` or `xargs -n 1`), a heredoc, here-string or `echo` fed to a bare
  shell, and a `$(…)` or backquoted substitution, quoted or not. So a `grep`, `sed`, commit message or
  issue body that only *mentions* a test run or a `sleep` is allowed, and a wrapped run is still
  refused. `runner_only` patterns are matched against each command with its quoted text emptied
  (`grep -n "pytest" x` is seen as `grep -n "" x`), and again from its command name on, past keywords
  and wrappers (`time pytest`, `do pytest`).

  It is not a full shell parser. Known gaps, accepted for a usage guard: a script file
  (`bash x.sh`, `cat x.sh | bash`), a script that is itself a substitution's output
  (`bash -c "$(cat <<EOF …)"`), a `$(…)` inside a heredoc whose delimiter is unquoted, a program that
  starts a test run itself (`python -c "subprocess…"`), and a stamp path the line doesn't show. On a line it can't read (an
  unclosed quote), every Bash rule allows the call.

  Exit code 2 blocks the call and shows the reason to the agent. It is a usage guard, not a security
  control: bad input, a broken config or a bug in the guard **fails open**.
- `runner.py`: runs test commands for agents.
  - `start <worktree> <tag> [--wait S] -- <command…>` runs the command detached (it outlives the tool
    call), waits up to 540 s, and prints a summary. Exit 124 means still running; `wait <tag>
    [--seconds S]` picks it up. Give the Bash call a 600000 ms timeout.
  - `check <worktree> <tag> [extra args…]` is `start` for `full_check`.
  - `mutate <worktree> <tag> --file F --find T --replace T [--wait S] -- <command…>` replaces text that
    occurs exactly once in F (inside the worktree), runs the command detached, and always restores F.
    With JUnit results: exit 0 KILLED (with the failing assertion), 1 SURVIVED, 3 NO TESTS RAN (not
    evidence). Without them: 1 SURVIVED, 5 FAILED with the output's tail to judge. Exit 4 if F could not
    be restored byte for byte.
  - `run [--stamp] <worktree> <tag> -- <command…>` is the blocking core. When `hang_marker` appears in the
    output it stops the run and reruns it, up to `attempts` times.
  - `prepush` is the pre-push hook's full suite (see "Check stamps").
  - The summary: JUnit counts and each failing test with its first message line, from `junit_globs` files
    written during the run; otherwise the exit code and the output's last 15 lines.
- **Check stamps.** After an exit-0 `check` whose extra arguments are all in `stampable_args`, and whose
  working tree (tracked and untracked, ignores respected, hashed in a temporary index) did not change
  during the run, the runner writes `$AGENT_LOG_DIR/check-passed/<tree hash>`. `prepush` skips the suite
  when the pushed tree has a stamp, so a push right after the orchestrator's full check doesn't repeat it.
  Any other tree runs `full_check`; an empty `full_check` fails the push. Agents can't forge a stamp: the
  guard refuses Bash writes there and `.claude/settings.json` denies Write and Edit there (for the default
  `/tmp/agent-runs`).
- `check-commits.sh <tmp-worktree> <tag> <sha>…`: the full suite on each commit in turn, in a temporary
  detached worktree. Run it with `run_in_background`.
- `usage_report.py [--pr ID] [--since YYYY-MM-DD] [--match NAME] [--projects DIR]`: per-PR token use from
  Claude Code's local transcripts (`~/.claude/projects`, folders whose name contains the repository's
  folder name). One row per `/orchestrate-pr` session (total, orchestrator, sub-agents, their count,
  turns and peak contexts, polls, runner and mutate calls, main model), then totals per day and per
  model. Each message is counted once: a transcript repeats a message's usage on every content-block
  line. It prints only numbers, dates, model names and a PR id that passes a strict pattern, never
  message text, and it writes nothing.
- Not part of any build, and not shipped.

<!-- MODULE graphify: BEGIN -->
`graphify_check.py` is a SessionStart hook. It checks that graphify, which saves reads through its code
graph, is installed at the pinned version (`PINNED_VERSION`) with its git hooks. For anything missing, it
prints an instruction the session gets as context: ask the user to run the exact install command, never
install it yourself, and grep and read as usual meanwhile. It prints nothing when all is well, always
exits 0, and stays silent on any error.
<!-- MODULE graphify: END -->

## Public interface
The hook contract (the tool call as JSON on stdin; exit 2 with the reason on stderr, or 0) and the
command lines above. `guard.json`:

| Key | Meaning |
|---|---|
| `max_whole_read_bytes` | Biggest text file that may be read whole. |
| `exempt_suffixes` | Suffixes that may always be read whole (images, PDFs). |
| `runner_only` | Regexes (Python `re.search`) for slow test commands that must go through `runner.py`, matched against each simple command with its quoted text emptied. Anchor them to the start of the command so an unquoted mention (`grep -n pytest x`) is allowed too. |
| `min_refused_sleep_seconds` | Shortest `sleep` refused as a wait. |

`runner.json`:

| Key | Meaning |
|---|---|
| `full_check` | The full-suite command as a list; the push hook runs it. |
| `stampable_args` | Extra arguments that don't narrow the suite (e.g. a no-cache flag). |
| `junit_globs` | JUnit XML report paths or globs, relative to the worktree. |
| `hang_marker` | Output text that means the run hung (stop and rerun), or `""`. |
| `attempts` | Runs before giving up on hangs (3). |

## Data it owns
None in the repo. The runner writes to `$AGENT_LOG_DIR` (default `/tmp/agent-runs`): `<tag>-<n>.log` per
attempt, `<tag>.out` and `<tag>.done` per job, mutation specs, and the `check-passed/` stamps.

## Configuration
`guard.json` and `runner.json`: static values, so checked-in files that SETUP.md fills. `runner_only`
examples, anchored to the start of a command: `"^\\s*(?:\\w+=\\S*\\s+)*(?:uv run\\s+)?pytest\\b"`,
`"^\\s*npm (run )?test\\b"`, `"^\\s*cargo test\\b"`. Environment:
`AGENT_LOG_DIR`, `AGENT_RUNNER_CONFIG` (another `runner.json`), `AGENT_POLL_SECONDS` (5) and
`AGENT_HANG_PAUSE_SECONDS` (10).

## Dependencies
Python 3.9+ standard library, git, bash. `usage_report.py` depends on Claude Code's transcript format
(JSON lines with `message.id`, `usage`, `model` and `timestamp`); a format change shows up as an empty or
zero report, not wrong figures.

## How to run & test
`python3 -I -m unittest discover -s tools/agent`. This also runs in the pre-push hook
(`tests-agent-guard`). `test_runner.py` drives each command against a throwaway git repository with a
fake test script (pass, fail, hang once, slow, no build, a tracked file changed mid-run, with and without
JUnit reports); it clears inherited `GIT_*` variables, because a git hook in a linked worktree exports
`GIT_DIR`.

To try the hook by hand:
`echo '{"tool_name":"Bash","tool_input":{"command":"sleep 30"}}' | python3 -I tools/agent/guard.py; echo $?`
