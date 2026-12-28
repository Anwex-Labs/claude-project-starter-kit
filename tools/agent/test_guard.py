"""Tests for guard.py: the PreToolUse hook that blocks whole reads of big files (Read or `cat`), slow test
commands run outside tools/agent/runner.py, waiting with sleep, and hand-written check stamps."""
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import guard  # noqa: E402

CONFIG = {
    "max_whole_read_bytes": 1000,
    "exempt_suffixes": [".png", ".pdf"],
    "runner_only": [r"\bpytest\b", r"gradlew\b.*\b(check|test)\b"],
    "min_refused_sleep_seconds": 5,
}

ANCHORED = dict(CONFIG, runner_only=[r"^\s*(?:\w+=\S*\s+)*pytest\b", r"^\s*(?:fvm\s+)?flutter\s+test\b"])
"""Patterns anchored to the start of a command, as SETUP.md advises: only a correct split catches a run."""


def read(path, **extra):
    return {"tool_name": "Read", "tool_input": dict({"file_path": str(path)}, **extra)}


def bash(command, background=None):
    tool_input = {"command": command}
    if background is not None:
        tool_input["run_in_background"] = background
    return {"tool_name": "Bash", "tool_input": tool_input}


class ReadRuleTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.root = Path(self.dir.name)
        self.big = self.root / "LOG.md"
        self.big.write_bytes(b"x" * 1001)
        self.at_limit = self.root / "small.md"
        self.at_limit.write_bytes(b"x" * 1000)

    def tearDown(self):
        self.dir.cleanup()

    def test_refuses_a_whole_read_of_a_big_file_and_says_what_to_do_instead(self):
        reason = guard.decide(read(self.big), CONFIG)
        self.assertIn("LOG.md", reason)
        self.assertIn("offset/limit", reason)
        self.assertIn("DIGEST.md", reason)

    def test_allows_a_file_at_the_limit(self):
        self.assertIsNone(guard.decide(read(self.at_limit), CONFIG))

    def test_allows_a_big_file_read_in_part(self):
        self.assertIsNone(guard.decide(read(self.big, offset=10, limit=5), CONFIG))
        self.assertIsNone(guard.decide(read(self.big, limit=5), CONFIG))
        self.assertIsNone(guard.decide(read(self.big, offset=10), CONFIG))

    def test_allows_exempt_suffixes_whatever_their_size(self):
        for name in ("diff_compare.png", "spec.PDF"):
            path = self.root / name
            path.write_bytes(b"x" * 5000)
            self.assertIsNone(guard.decide(read(path), CONFIG), name)

    def test_allows_a_path_that_does_not_exist(self):
        self.assertIsNone(guard.decide(read(self.root / "missing.md"), CONFIG))


class RunnerRuleTest(unittest.TestCase):
    def assert_refused(self, command, background=None, config=CONFIG):
        reason = guard.decide(bash(command, background), config)
        self.assertIsNotNone(reason, command)
        self.assertIn("runner.py start", reason)
        self.assertIn("timeout", reason)

    def assert_allowed(self, command, background=None, config=CONFIG):
        self.assertIsNone(guard.decide(bash(command, background), config), command)

    def test_refuses_a_listed_command_in_the_foreground(self):
        self.assert_refused("pytest -q")
        self.assert_refused("cd /w && ./gradlew :app:check > log 2>&1")
        self.assert_refused("pytest tests/ | tee out.log")
        self.assert_refused("ruff check . ; pytest")

    def test_refuses_a_backgrounded_run_too_because_watching_its_log_is_polling(self):
        self.assert_refused("pytest -q > /tmp/x.log 2>&1 &")
        self.assert_refused("pytest -q", background=True)
        self.assert_refused("make build > a.log 2>&1 & pytest")

    def test_allows_the_runner_even_though_its_arguments_name_the_command(self):
        self.assert_allowed("python3 -I tools/agent/runner.py start /w t1 -- pytest -q tests/test_x.py")
        self.assert_allowed("cd /w && python3 -I tools/agent/runner.py mutate /w m1 --file a.py --find x "
                            "--replace y -- pytest -q")

    def test_the_runner_does_not_excuse_a_later_direct_run(self):
        self.assert_refused("python3 -I tools/agent/runner.py wait t1; pytest -q")

    def test_allows_commands_that_match_no_pattern(self):
        self.assert_allowed("./gradlew assembleRelease")
        self.assert_allowed("git log --oneline -3")

    def test_an_empty_pattern_list_blocks_nothing(self):
        self.assert_allowed("pytest -q", config=dict(CONFIG, runner_only=[]))

    def test_text_inside_quotes_neither_splits_a_segment_nor_counts_as_a_command(self):
        self.assert_allowed('grep -n "App:\\|pytest --cov" README.md')
        self.assert_allowed("grep -n 'x|pytest' notes.md")
        self.assert_allowed("sed -i '' 's/run it/a \\&\\& pytest -q/' README.md")
        self.assert_allowed('git commit -m "fix: the runner; now pytest passes"')
        self.assert_allowed('gh issue comment 7 --body "it refused ls & pytest -q"')

    def test_heredoc_bodies_are_text_not_commands(self):
        self.assert_allowed("cat > notes.md <<'EOF'\nrun pytest -q\nthen ./gradlew check\nEOF")
        self.assert_allowed("gh issue create --body-file - <<EOF\n- a | pytest -q && b\nEOF\necho done")
        self.assert_allowed("cat <<-EOF > a.md\n\tpytest\n\tEOF\ncat <<B > b.md\nEOF\npytest\nB")

    def test_real_runs_are_still_refused_whatever_wraps_them(self):
        for command in ('FOO="a b" pytest -q', "(cd /w && pytest)", "(pytest)", 'bash -c "cd /w && pytest -q"',
                        "sh -ec 'pytest'", 'eval "pytest -q"', "echo 'a|b' | pytest", "cd /w && \\\npytest -q",
                        "echo a#b; pytest", "echo x && time pytest", "timeout 600 pytest", "nice -n 10 pytest",
                        "for f in a; do pytest; done", "{ pytest; }", 'x="$(cd /w && pytest)"',
                        "echo `pytest -q`", 'echo "`pytest -q`"', "echo $'it\\'s' && pytest",
                        'x="$( (cd /w) && pytest)"', "env - pytest",
                        "git commit -m \"$(cat <<'EOF'\nfix: x (see #7\nEOF\n)\" && pytest",
                        "gh pr create --body \"$(cat <<-'EOF'\n\t1) x\n\tEOF\n)\" && pytest",
                        "x=\"$(echo ')' && pytest)\"", "x=\"$(echo \\) && pytest)\"",
                        "x=\"$(echo \"a\\\")\" && pytest)\"",
                        "cat > notes.md <<'EOF'\nnot run\nEOF\npytest -q", "cat <<A <<B\nEOF\nA\npytest\nB\npytest"):
            self.assert_refused(command, config=ANCHORED)

    def test_a_script_fed_to_a_shell_on_stdin_is_a_run(self):
        for command in ("bash <<'EOF'\ncd /w && flutter test\nEOF", "bash -s an-arg <<'EOF'\npytest\nEOF",
                        "cat <<'EOF' | bash\npytest -q\nEOF", 'echo "cd /w && pytest" | bash',
                        'bash <<< "cd /w && pytest"', "cat <<< 'pytest' | sh", "cat <<'EOF' |& bash\npytest\nEOF",
                        "printf 'cd /w && pytest' | sh"):
            self.assert_refused(command, config=ANCHORED)

    def test_a_shell_that_runs_a_script_file_or_is_only_an_argument_reads_no_script(self):
        for command in ("echo bash <<'EOF'\npytest\nEOF", "bash --posix tools/x.sh <<'EOF'\npytest\nEOF",
                        "bash -- -c 'pytest'", "command -v pytest", "command -V flutter"):
            self.assert_allowed(command, config=ANCHORED)

    def test_a_commit_or_pr_body_in_a_quoted_heredoc_substitution_is_text(self):
        for body in ("1) The guard reads quotes.\n2) `flutter test --coverage` still goes through the runner.",
                     "a) run `pytest -q`", "Done :) and `sleep 30` is refused now.", "it's (still) \"fine\""):
            command = "gh pr create --body \"$(cat <<'EOF'\n" + body + "\nEOF\n)\""
            self.assertIsNone(guard.decide(bash(command), ANCHORED), command)

    def test_shell_options_and_wrappers_do_not_hide_a_c_script(self):
        for command in ("bash -o pipefail -c 'cd /w && pytest | tail -5'", "bash -euo pipefail -c 'pytest'",
                        "bash --rcfile x -c 'pytest'", "bash -O extglob -c 'pytest'",
                        "timeout 600 bash -c 'pytest'", "xargs -n 1 bash -c 'pytest'",
                        "sudo -u me bash -c 'pytest'", "env -u X bash -c 'pytest'", "bash -c -e 'pytest'"):
            self.assert_refused(command, config=ANCHORED)

    def test_comments_and_escaped_quotes_are_text(self):
        for command in ("ls  # then; pytest -q", 'echo "say \\"hi; pytest\\""', "echo 'it''s; pytest'",
                        'echo "\\$(pytest -q)"', "bash tools/x.sh <<'EOF'\npytest\nEOF"):
            self.assert_allowed(command, config=ANCHORED)
        self.assert_refused('echo "a \\` b"; pytest', config=ANCHORED)

    def test_allows_the_runner_with_a_bash_c_command(self):
        self.assert_allowed('python3 -I tools/agent/runner.py start . t1 -- bash -c "cd app && flutter test x"',
                            config=ANCHORED)

    def test_a_null_pattern_list_blocks_nothing(self):
        self.assert_allowed("pytest -q", config=dict(CONFIG, runner_only=None))

    def test_anchored_patterns_allow_mentions_and_still_catch_wrapped_runs(self):
        config = dict(CONFIG, runner_only=[r"^\s*(?:\w+=\S*\s+)*pytest\b"])
        self.assert_allowed('grep -n "x\\|pytest" README.md', config=config)
        self.assert_allowed("echo 'pytest -q' && ls", config=config)
        self.assertIsNotNone(guard.decide(bash("cd /w && pytest -q"), config))
        self.assertIsNotNone(guard.decide(bash('bash -c "cd /w && pytest -q"'), config))

    def test_a_command_it_cannot_parse_fails_open(self):
        self.assert_allowed('pytest "unterminated')
        self.assert_allowed("pytest 'unterminated")


class SleepRuleTest(unittest.TestCase):
    def test_refuses_waiting_with_sleep_and_names_the_runner_wait(self):
        for command in ("sleep 30; tail -5 /tmp/x.log", "sleep 5 && grep x y.out",
                        "while ! grep -q done x.log; do sleep 10; done", "sleep 1m", "sleep 7.5"):
            reason = guard.decide(bash(command), CONFIG)
            self.assertIsNotNone(reason, command)
            self.assertIn("runner.py wait", reason)

    def test_allows_a_short_pause_and_a_backgrounded_sleep(self):
        self.assertIsNone(guard.decide(bash("sleep 1.2"), CONFIG))
        self.assertIsNone(guard.decide(bash("sleep 4"), CONFIG))
        self.assertIsNone(guard.decide(bash("sleep 60", background=True), CONFIG))
        self.assertIsNone(guard.decide(bash("grep -n 'sleep 30' x.sh"), CONFIG))

    def test_a_sleep_in_quotes_or_a_heredoc_is_text(self):
        self.assertIsNone(guard.decide(bash('echo "wait; sleep 30"'), CONFIG))
        self.assertIsNone(guard.decide(bash("cat > poll.sh <<'EOF'\nsleep 30\nEOF"), CONFIG))
        self.assertIsNotNone(guard.decide(bash("cat > poll.sh <<'EOF'\nx\nEOF\nsleep 30"), CONFIG))

    def test_refuses_a_sleep_behind_a_wrapper_a_substitution_or_a_shell(self):
        for command in ("timeout 60 sleep 30", "diff <(sleep 30) b", "bash <<'EOF'\nsleep 30\nEOF"):
            self.assertIsNotNone(guard.decide(bash(command), CONFIG), command)

    def test_the_threshold_is_configurable(self):
        self.assertIsNone(guard.decide(bash("sleep 30"), dict(CONFIG, min_refused_sleep_seconds=60)))


class CatRuleTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.root = Path(self.dir.name)
        (self.root / "docs").mkdir()
        (self.root / "docs" / "big.md").write_bytes(b"x" * 1001)
        (self.root / "small.md").write_bytes(b"x" * 100)

    def tearDown(self):
        self.dir.cleanup()

    def decide(self, command):
        return guard.decide({"tool_name": "Bash", "cwd": str(self.root), "tool_input": {"command": command}},
                            CONFIG)

    def test_refuses_cat_of_a_big_file_like_a_whole_read(self):
        for command in ("cat docs/big.md", "cat -n docs/big.md", "cd docs && cat big.md",
                        "cat " + str(self.root / "docs" / "big.md")):
            reason = self.decide(command)
            self.assertIsNotNone(reason, command)
            self.assertIn("big.md", reason)

    def test_allows_small_piped_or_redirected_files_and_heredocs(self):
        for command in ("cat small.md", "cat docs/big.md | grep -n x", "cat docs/big.md > /tmp/c.md",
                        "cat > notes.md <<'EOF'\nhi\nEOF", "cat missing.md", "cat docs/big.md|head -5",
                        "cat < docs/big.md >> /tmp/c.md", "echo 'cat docs/big.md'"):
            self.assertIsNone(self.decide(command), command)

    def test_refuses_cat_of_a_big_file_after_quoted_text_or_with_stderr_redirected(self):
        for command in ('echo "a; b" ; cat docs/big.md', 'cat "docs/big.md" 2>/dev/null', "cat < docs/big.md",
                        "cat docs/big.md < /dev/null", "cat docs/big.md 1>&2"):
            reason = self.decide(command)
            self.assertIsNotNone(reason, command)
            self.assertIn("big.md", reason)

    def test_a_heredoc_cat_is_allowed(self):
        self.assertIsNone(self.decide("cat <<EOF\nx\nEOF"))

    def test_an_unknown_home_directory_is_taken_as_a_plain_folder_name(self):
        (self.root / "~no_such_user_zz").mkdir()
        (self.root / "~no_such_user_zz" / "big.md").write_bytes(b"x" * 1001)
        self.assertIn("big.md", self.decide("cd ~no_such_user_zz && cat big.md"))


class StampRuleTest(unittest.TestCase):
    def test_refuses_writing_a_check_stamp_by_hand(self):
        for command in ("touch /tmp/agent-runs/check-passed/abc", "echo ok > /tmp/agent-runs/check-passed/abc"):
            reason = guard.decide(bash(command), CONFIG)
            self.assertIsNotNone(reason, command)
            self.assertIn("stamp", reason)

    def test_refuses_stamp_writes_however_they_are_wrapped(self):
        for command in ('cp a "/tmp/agent-runs/check-passed/abc"',
                        'bash -c "cd /w && touch /tmp/agent-runs/check-passed/abc"',
                        "cat > /tmp/agent-runs/check-passed/abc <<'EOF'\nok\nEOF",
                        "python3 - <<'EOF'\nopen('/tmp/agent-runs/check-passed/abc', 'w')\nEOF",
                        "printf ok >> /tmp/agent-runs/check-passed/abc",
                        "echo ok >& /tmp/agent-runs/check-passed/abc",
                        "timeout 5 touch /tmp/agent-runs/check-passed/abc",
                        "echo ok | timeout 5 tee /tmp/agent-runs/check-passed/abc",
                        "uv run python -c \"open('/tmp/agent-runs/check-passed/abc', 'w')\"",
                        "bash tools/stamp.sh /tmp/agent-runs/check-passed/abc",
                        "find /tmp/agent-runs/check-passed -exec touch {} +",
                        "cd /tmp/agent-runs/check-passed && echo ok > abc",
                        "D=/tmp/agent-runs/check-passed; touch $D/abc",
                        "export D=/tmp/agent-runs/check-passed; echo ok > $D/abc",
                        "node -e \"require('fs').writeFileSync('/tmp/agent-runs/check-passed/abc', '')\"",
                        "ruby -e \"File.write('/tmp/agent-runs/check-passed/abc', '')\""):
            reason = guard.decide(bash(command), CONFIG)
            self.assertIsNotNone(reason, command)
            self.assertIn("stamp", reason)

    def test_allows_looking_at_the_stamps(self):
        for command in ("ls /tmp/agent-runs/check-passed/", "ls /tmp/agent-runs/check-passed 2>/dev/null",
                        "ls /tmp/agent-runs/check-passed 2>&1", "ls /tmp/agent-runs/check-passed > /tmp/list.txt",
                        "cd /tmp/agent-runs/check-passed && ls 2>&1", "cd /tmp/agent-runs/check-passed && ls >&-",
                        'grep -n "touch" /tmp/agent-runs/check-passed/abc', "cp a b  # not the check-passed folder"):
            self.assertIsNone(guard.decide(bash(command), CONFIG), command)

    def test_allows_text_that_only_mentions_writing_a_stamp(self):
        for command in ('gh issue comment 7 --body "it refused touch check-passed/x > y"',
                        "cat > notes.md <<'EOF'\ntouch /tmp/agent-runs/check-passed/abc\nEOF",
                        "grep -rn check-passed tools/ > /tmp/hits.txt"):
            self.assertIsNone(guard.decide(bash(command), CONFIG), command)


class GitBypassRuleTest(unittest.TestCase):
    def refused(self, command):
        reason = guard.decide(bash(command), CONFIG)
        return reason is not None and "git" in reason

    def test_refuses_a_force_push_wherever_the_flag_is(self):
        for command in ("git push --force", "git push origin main --force", "git push origin main -f",
                        "git push -uf origin x", "git push origin +main", "git -C ../wt push origin x --force",
                        "cd x && git push origin x -f", "bash -c 'git push origin x --force'"):
            self.assertTrue(self.refused(command), command)

    def test_refuses_skipping_hooks_and_adding_ignored_files(self):
        for command in ("git commit -m 'a change' --no-verify", "git commit -nm x", "git commit -an -m x",
                        "git push origin x --no-verify", "git add secrets/a -f", "git add --force x"):
            self.assertTrue(self.refused(command), command)

    def test_allows_ordinary_git_commands(self):
        for command in ("git push -u origin feat/x", "git push --force-with-lease origin x", "git push -n origin x",
                        "git push -ofoo origin x", "git push origin --delete x", "git add -A", "git add -- -f",
                        "git commit -am x", "git commit -mfinal", "git commit -F notes.md", "git log -n 5",
                        "git branch -f x", "git fetch --force"):
            self.assertIsNone(guard.decide(bash(command), CONFIG), command)

    def test_allows_text_that_only_mentions_a_bypass(self):
        for command in ('git commit -m "Refuse git push --force and --no-verify"',
                        "git commit -m \"$(cat <<'EOF'\nRefuse\ngit push origin x --force\nEOF\n)\"",
                        'grep -rn "git push --force" .'):
            self.assertIsNone(guard.decide(bash(command), CONFIG), command)


class ConfigTest(unittest.TestCase):
    def test_loads_the_shipped_config_and_it_is_well_formed(self):
        config = guard.load_config()
        self.assertGreater(config["max_whole_read_bytes"], 0)
        self.assertIsInstance(config["runner_only"], list)
        self.assertIn(".png", config["exempt_suffixes"])
        self.assertEqual(set(guard.DEFAULTS), set(guard.load_config()), "guard.json has unknown or missing keys")
        self.assertEqual(set(guard.DEFAULTS), set(json.loads(guard.CONFIG_PATH.read_text())))

    def test_a_missing_or_broken_config_falls_back_to_defaults(self):
        with tempfile.TemporaryDirectory() as d:
            broken = Path(d) / "guard.json"
            broken.write_text("{not json")
            self.assertEqual(guard.DEFAULTS, guard.load_config(broken))
            self.assertEqual(guard.DEFAULTS, guard.load_config(Path(d) / "absent.json"))


class OtherInputTest(unittest.TestCase):
    def test_other_tools_and_malformed_input_are_allowed(self):
        self.assertIsNone(guard.decide({"tool_name": "Edit", "tool_input": {"file_path": "x"}}, CONFIG))
        self.assertIsNone(guard.decide({}, CONFIG))
        self.assertIsNone(guard.decide({"tool_name": "Bash", "tool_input": "not a dict"}, CONFIG))
        self.assertIsNone(guard.decide({"tool_name": "Read", "tool_input": {"file_path": 7}}, CONFIG))


class MainTest(unittest.TestCase):
    def run_main(self, stdin_text):
        err = io.StringIO()
        code = guard.main(io.StringIO(stdin_text), err, CONFIG)
        return code, err.getvalue()

    def test_blocks_with_exit_code_2_and_the_reason_on_stderr(self):
        code, err = self.run_main(json.dumps(bash("pytest")))
        self.assertEqual(2, code)
        self.assertIn("runner.py", err)

    def test_allows_with_exit_code_0_and_no_output(self):
        self.assertEqual((0, ""), self.run_main(json.dumps(bash("ls"))))

    def test_unreadable_input_fails_open(self):
        self.assertEqual((0, ""), self.run_main("not json"))

    def test_an_error_inside_the_guard_fails_open_quietly(self):
        err = io.StringIO()
        code = guard.main(io.StringIO(json.dumps(read("x.md"))), err, dict(CONFIG, exempt_suffixes=None))
        self.assertEqual((0, ""), (code, err.getvalue()))


if __name__ == "__main__":
    unittest.main()
