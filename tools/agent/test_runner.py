"""Tests for runner.py: test runs with an optional hang retry and a JUnit or tail summary, detached start
and wait, mutation runs that always restore the file, and the check stamp the pre-push hook trusts.

Each test builds a throwaway git repository with a fake test script whose behaviour is chosen by files in
`$FAKE_DIR`, and points the runner at its own `runner.json` through `AGENT_RUNNER_CONFIG`. Inherited
`GIT_*` variables are cleared: a git hook in a linked worktree exports `GIT_DIR`, which would point every
`git -C <throwaway repo>` here at the real repository."""
import io
import json
import os
import stat
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import runner  # noqa: E402

FAKE_TESTS = r"""#!/bin/bash
# A fake test suite. Behaviour files in $FAKE_DIR: hang-once, sleep, fail, nobuild, touch-tracked.
echo "$@" >> "$FAKE_DIR/calls"
n=$(( $(cat "$FAKE_DIR/count" 2>/dev/null || echo 0) + 1 )); echo $n > "$FAKE_DIR/count"
if [ -f "$FAKE_DIR/hang-once" ] && [ $n -eq 1 ]; then echo "WEDGED: suite stopped responding"; sleep 30; exit 1; fi
[ -f "$FAKE_DIR/sleep" ] && sleep "$(cat "$FAKE_DIR/sleep")"
[ -f "$FAKE_DIR/touch-tracked" ] && echo changed >> tracked.txt
if [ -f "$FAKE_DIR/nobuild" ]; then echo "SyntaxError: invalid syntax"; exit 2; fi
mkdir -p reports
if grep -q MUTANT src/rule.py || [ -f "$FAKE_DIR/fail" ]; then
  cat > reports/junit.xml <<'XML'
<testsuites><testsuite name="test_rule" tests="2" failures="1" errors="0" skipped="0">
<testcase classname="test_rule" name="test_accepts_one"/>
<testcase classname="test_rule" name="test_refuses_zero"><failure message="AssertionError: Refused != Accepted&#10;more">trace</failure></testcase>
</testsuite></testsuites>
XML
  echo "1 failed, 1 passed"; exit 1
fi
cat > reports/junit.xml <<'XML'
<testsuites><testsuite name="test_rule" tests="2" failures="0" errors="0" skipped="1">
<testcase classname="test_rule" name="test_accepts_one"/>
<testcase classname="test_rule" name="test_refuses_zero"><skipped/></testcase>
</testsuite></testsuites>
XML
echo "1 passed, 1 skipped"; exit 0
"""


class RepoTestCase(unittest.TestCase):
    """A throwaway repository with a fake test script, a private log directory and runner config."""

    junit = True

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.repo, self.fake, self.logs = base / "repo", base / "fake", base / "logs"
        for d in (self.repo / "src", self.fake, self.logs):
            d.mkdir(parents=True)
        script = self.repo / "fake-tests.sh"
        script.write_text(FAKE_TESTS)
        script.chmod(script.stat().st_mode | stat.S_IEXEC)
        (self.repo / "tracked.txt").write_text("one\n")
        self.rule = self.repo / "src" / "rule.py"
        self.rule.write_text("def allowed(limit):\n    return limit >= 1\n")
        (self.repo / ".gitignore").write_text("reports/\n")
        self.config = base / "runner.json"
        self.config.write_text(json.dumps({
            "full_check": ["./fake-tests.sh", "all"],
            "stampable_args": ["--no-cache"],
            "junit_globs": ["reports/*.xml"] if self.junit else [],
            "hang_marker": "WEDGED",
            "attempts": 3,
        }))
        self.saved_git_env = {k: v for k, v in os.environ.items() if k.startswith(("GIT_", "PRE_COMMIT_"))}
        for key in self.saved_git_env:
            del os.environ[key]
        self.env = {
            "FAKE_DIR": str(self.fake), "AGENT_LOG_DIR": str(self.logs), "AGENT_RUNNER_CONFIG": str(self.config),
            "AGENT_POLL_SECONDS": "0.05", "AGENT_HANG_PAUSE_SECONDS": "0",
            "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
            "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid",
        }
        self.saved_env = {k: os.environ.get(k) for k in self.env}
        self.saved_cwd = os.getcwd()
        os.environ.update(self.env)
        self.git("init", "-q")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "init")

    def tearDown(self):
        os.chdir(self.saved_cwd)
        for key, value in self.saved_env.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        os.environ.update(self.saved_git_env)
        self.tmp.cleanup()

    def git(self, *args):
        return subprocess.run(["git", "-C", str(self.repo)] + list(args), check=True,
                              capture_output=True, text=True).stdout.strip()

    def behave(self, *names, **values):
        for name in names:
            (self.fake / name).write_text("1")
        for name, value in values.items():
            (self.fake / name).write_text(str(value))

    def calls(self):
        path = self.fake / "calls"
        return path.read_text().splitlines() if path.exists() else []

    def stamps(self):
        d = self.logs / "check-passed"
        return sorted(p.name for p in d.iterdir()) if d.exists() else []

    def cli(self, *args):
        out = io.StringIO()
        with redirect_stdout(out):
            code = runner.main(list(args))
        return code, out.getvalue()


class RunTest(RepoTestCase):
    def test_a_passing_run_prints_junit_counts_and_writes_the_done_file(self):
        code, out = self.cli("run", str(self.repo), "t1", "--", "./fake-tests.sh", "one")
        self.assertEqual(0, code)
        self.assertIn("tests 2, failed 0, errors 0, skipped 1", out)
        self.assertTrue((self.logs / "t1.done").read_text().startswith("exit=0\n"))

    def test_a_failing_run_names_each_failing_test_with_its_first_message_line(self):
        self.behave("fail")
        code, out = self.cli("run", str(self.repo), "t2", "--", "./fake-tests.sh")
        self.assertEqual(1, code)
        self.assertIn("FAILED test_rule > test_refuses_zero: AssertionError: Refused != Accepted", out)
        self.assertNotIn("more", out)

    def test_results_left_from_an_earlier_run_are_not_counted(self):
        self.cli("run", str(self.repo), "t3a", "--", "./fake-tests.sh")
        self.behave("nobuild")
        code, out = self.cli("run", str(self.repo), "t3b", "--", "./fake-tests.sh")
        self.assertEqual(2, code)
        self.assertIn("no test results newer than this run", out)
        self.assertIn("SyntaxError", out)

    def test_a_hang_is_killed_and_rerun(self):
        self.behave("hang-once")
        started = time.time()
        code, out = self.cli("run", str(self.repo), "t4", "--", "./fake-tests.sh")
        self.assertEqual(0, code)
        self.assertLess(time.time() - started, 20, "the hung attempt was waited out instead of killed")
        self.assertIn("=== t4 attempt 1 HANG", out)
        self.assertEqual(2, len(self.calls()))

    def test_a_missing_command_is_refused(self):
        code, out = self.cli("run", str(self.repo), "t5", "--")
        self.assertEqual(2, code)


class TailSummaryTest(RepoTestCase):
    junit = False

    def test_without_junit_globs_the_summary_is_the_exit_code_and_the_output_tail(self):
        self.behave("fail")
        code, out = self.cli("run", str(self.repo), "t6", "--", "./fake-tests.sh")
        self.assertEqual(1, code)
        self.assertIn("exit 1; last lines of the output:", out)
        self.assertIn("1 failed, 1 passed", out)


class CheckAndStampTest(RepoTestCase):
    def test_a_passing_full_check_stamps_the_working_tree_and_prepush_then_skips(self):
        self.rule.write_text("def allowed(limit):\n    return limit > 0\n")
        code, _ = self.cli("check", str(self.repo), "c1", "--no-cache")
        self.assertEqual(0, code)
        self.assertEqual(["all --no-cache"], self.calls())
        self.git("commit", "-q", "-am", "change")
        self.assertEqual([self.git("rev-parse", "HEAD^{tree}")], self.stamps())
        os.chdir(self.repo)
        code, out = self.cli("prepush")
        self.assertEqual(0, code)
        self.assertIn("already passed", out)
        self.assertEqual(1, len(self.calls()))

    def test_no_stamp_for_a_failed_narrowed_or_changing_run_or_a_plain_run(self):
        self.behave("fail")
        self.cli("check", str(self.repo), "c2")
        (self.fake / "fail").unlink()
        self.cli("check", str(self.repo), "c3", "-k", "rule")
        self.cli("run", str(self.repo), "c4", "--", "./fake-tests.sh", "all")
        self.behave("touch-tracked")
        self.cli("check", str(self.repo), "c5")
        self.assertEqual([], self.stamps())

    def test_the_stamp_hashes_the_named_worktree_even_with_an_inherited_git_dir(self):
        other = Path(self.tmp.name) / "other"
        other.mkdir()
        subprocess.run(["git", "-C", str(other), "init", "-q"], check=True, capture_output=True)
        os.environ["GIT_DIR"] = str(other / ".git")
        try:
            code, _ = self.cli("check", str(self.repo), "c6")
        finally:
            del os.environ["GIT_DIR"]
        self.assertEqual(0, code)
        self.assertEqual([self.git("rev-parse", "HEAD^{tree}")], self.stamps())
        self.assertFalse((other / ".git" / "index").exists())

    def test_prepush_runs_the_full_check_when_the_tree_has_no_stamp(self):
        os.chdir(self.repo)
        self.behave("fail")
        code, _ = self.cli("prepush")
        self.assertEqual(1, code)
        self.assertEqual(["all"], self.calls())

    def test_an_empty_full_check_fails_closed(self):
        self.config.write_text(json.dumps({"full_check": []}))
        os.chdir(self.repo)
        code, out = self.cli("prepush")
        self.assertEqual(1, code)
        self.assertIn("full_check", out)
        code, out = self.cli("check", str(self.repo), "c7")
        self.assertEqual(2, code)


class StartWaitTest(RepoTestCase):
    def test_start_waits_for_a_quick_run_and_prints_its_summary(self):
        code, out = self.cli("start", str(self.repo), "w1", "--wait", "30", "--", "./fake-tests.sh")
        self.assertEqual(0, code)
        self.assertIn("tests 2, failed 0", out)

    def test_a_run_longer_than_the_wait_keeps_going_and_wait_picks_it_up(self):
        self.behave(sleep=2)
        code, out = self.cli("start", str(self.repo), "w2", "--wait", "0.3", "--", "./fake-tests.sh")
        self.assertEqual(124, code)
        self.assertIn("runner.py wait w2", out)
        code, out = self.cli("wait", "w2", "--seconds", "30")
        self.assertEqual(0, code)
        self.assertIn("tests 2, failed 0", out)

    def test_wait_for_an_unknown_tag_says_so(self):
        code, out = self.cli("wait", "nope", "--seconds", "0.1")
        self.assertEqual(2, code)
        self.assertIn("no run tagged nope", out)


class MutateTest(RepoTestCase):
    def mutate(self, tag, find, replace):
        return self.cli("mutate", str(self.repo), tag, "--file", "src/rule.py", "--find", find, "--replace",
                        replace, "--wait", "30", "--", "./fake-tests.sh")

    def test_a_killed_mutant_reports_the_failing_assertion_and_the_file_is_restored(self):
        original = self.rule.read_bytes()
        code, out = self.mutate("m1", ">= 1", "> 1  # MUTANT")
        self.assertEqual(0, code)
        self.assertIn("KILLED", out)
        self.assertIn("test_refuses_zero: AssertionError", out)
        self.assertEqual(original, self.rule.read_bytes())

    def test_a_surviving_mutant_is_reported_and_the_file_is_restored(self):
        original = self.rule.read_bytes()
        code, out = self.mutate("m2", ">= 1", "> 0")
        self.assertEqual(1, code)
        self.assertIn("SURVIVED", out)
        self.assertEqual(original, self.rule.read_bytes())

    def test_a_mutant_that_does_not_build_is_not_evidence(self):
        self.behave("nobuild")
        code, out = self.mutate("m3", ">= 1", "> 1  # MUTANT")
        self.assertEqual(3, code)
        self.assertIn("NO TESTS RAN", out)

    def test_find_text_must_occur_exactly_once_and_nothing_runs_otherwise(self):
        for find in ("absent", "l"):
            code, out = self.mutate("m4", find, "x")
            self.assertEqual(2, code, find)
            self.assertIn("make --find unique", out)
        self.assertEqual([], self.calls())

    def test_refuses_a_file_outside_the_worktree(self):
        code, out = self.cli("mutate", str(self.repo), "m5", "--file", "../fake/x", "--find", "a",
                             "--replace", "b", "--", "./fake-tests.sh")
        self.assertEqual(2, code)
        self.assertIn("inside the worktree", out)


class MutateWithoutJunitTest(RepoTestCase):
    junit = False

    def test_without_junit_a_failing_run_is_reported_for_the_agent_to_judge(self):
        code, out = self.cli("mutate", str(self.repo), "m6", "--file", "src/rule.py", "--find", ">= 1",
                             "--replace", "> 1  # MUTANT", "--wait", "30", "--", "./fake-tests.sh")
        self.assertEqual(5, code)
        self.assertIn("FAILED (exit 1)", out)
        self.assertIn("1 failed, 1 passed", out)


if __name__ == "__main__":
    unittest.main()
