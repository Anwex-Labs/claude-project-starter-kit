"""Tests for graphify_check.py: what a session is told when graphify is missing or out of date.

Run: python3 -I -m unittest discover -s tools/agent
"""

import io
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import graphify_check  # noqa: E402

PINNED = graphify_check.PINNED_VERSION
HOOK = "#!/bin/sh\n# graphify post-commit hook\ngraphify hook-rebuild\n"


def report(installed=True, version_output=None, post_commit=HOOK):
    """Run main() against a faked machine; return (exit code, what the session is told)."""
    out = io.StringIO()
    code = graphify_check.main(
        find=lambda: "/home/u/.local/bin/graphify" if installed else None,
        version_of=lambda path: version_output if version_output is not None else f"graphify {PINNED}\n",
        read_post_commit=lambda: post_commit,
        out=out,
    )
    return code, out.getvalue()


class GraphifyCheckTest(unittest.TestCase):
    def test_says_nothing_when_the_pinned_version_and_its_git_hooks_are_installed(self):
        self.assertEqual(report(), (0, ""))

    def test_asks_the_user_to_install_it_when_graphify_is_missing(self):
        code, told = report(installed=False)
        self.assertEqual(code, 0)
        self.assertIn("graphify is not installed", told)
        self.assertIn("Ask the user", told)
        self.assertIn(f"uv tool install graphifyy=={PINNED}", told)
        self.assertIn("graphify hook install", told)
        self.assertIn("Do not install it yourself", told)

    def test_asks_for_the_pinned_version_when_another_is_installed(self):
        _, told = report(version_output="graphify 0.9.80\n")
        self.assertIn(f"graphify 0.9.80 is installed, but this repo pins {PINNED}", told)
        self.assertIn(f"uv tool install --force graphifyy=={PINNED}", told)

    def test_asks_for_the_git_hooks_when_post_commit_does_not_run_graphify(self):
        _, told = report(post_commit="#!/bin/sh\npre-commit run\n")
        self.assertIn("graphify's git hooks are not installed", told)
        self.assertIn("graphify hook install", told)
        self.assertNotIn("uv tool install", told)

    def test_asks_for_the_git_hooks_when_there_is_no_post_commit_hook(self):
        _, told = report(post_commit=None)
        self.assertIn("graphify's git hooks are not installed", told)

    def test_an_unreadable_version_counts_as_another_version(self):
        _, told = report(version_output="")
        self.assertIn(f"an unknown graphify version is installed, but this repo pins {PINNED}", told)

    def test_tells_the_session_to_fall_back_to_grep_and_read_meanwhile(self):
        _, told = report(installed=False)
        self.assertIn("grep and read files as usual", told)

    def test_never_fails_the_session_even_if_a_check_raises(self):
        def broken():
            raise OSError("boom")

        out = io.StringIO()
        code = graphify_check.main(find=broken, version_of=lambda p: "", read_post_commit=lambda: HOOK, out=out)
        self.assertEqual((code, out.getvalue()), (0, ""))


if __name__ == "__main__":
    unittest.main()
