"""Tests for changelog.py: release notes come from CHANGELOG.md, and a PR that reaches projects needs them."""
import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import changelog  # noqa: E402

REPO = Path(__file__).resolve().parents[2]

ENTRY = """## 1.1.0
### Added
- A thing.
### Behaviour changes
- None.
### Action needed
- None.
### How to check
- Run it.
"""


def write(root, path, text):
    target = root / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")


def git(root, *args):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args], cwd=root, check=True,
                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT)


class NotesTest(unittest.TestCase):
    def test_returns_only_that_versions_section(self):
        text = "# Changelog\n\n" + ENTRY + "\n## 1.0.0\n- First.\n"
        self.assertEqual(changelog.section(text, "1.0.0"), "- First.")
        self.assertIn("- A thing.", changelog.section(text, "1.1.0"))
        self.assertNotIn("First", changelog.section(text, "1.1.0"))

    def test_a_version_without_a_section_is_none(self):
        self.assertIsNone(changelog.section(ENTRY, "1.1"))
        self.assertIsNone(changelog.section(ENTRY, "2.0.0"))

    def test_sections_between_two_versions_compare_as_numbers(self):
        text = "## 1.10.0\n- ten\n## 1.9.0\n- nine\n## 1.8.0\n- eight\n"
        found = changelog.sections_between(text, "1.8.0", "1.10.0")
        self.assertEqual([version for version, _ in found], ["1.10.0", "1.9.0"])


class PublishedNotesTest(unittest.TestCase):
    def test_every_release_says_how_to_update_and_revert(self):
        for version in ("1.7.0", changelog.kit_version(REPO)):
            shown = io.StringIO()
            with contextlib.redirect_stdout(shown), contextlib.redirect_stderr(io.StringIO()):
                changelog.main(["notes", version])
            self.assertTrue(shown.getvalue().startswith("### Added"), version)
            self.assertIn("`/update-kit undo`", shown.getvalue().split("### Update or revert")[1])

    def test_the_guide_section_it_links_to_exists(self):
        self.assertIn("/docs/GUIDE.md#go-back", changelog.UPDATE_OR_REVERT)
        self.assertIn("\n### Go back\n", (REPO / "docs/GUIDE.md").read_text(encoding="utf-8"))


class CheckTest(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.root = Path(holder.name)
        write(self.root, "tools/kit/manifest.json", json.dumps({"kit_only": ["README.md", "CHANGELOG.md", "tools/kit/*"]}))
        write(self.root, "README.md", "**Version 1.0.0**\n")
        write(self.root, "CHANGELOG.md", ENTRY.replace("1.1.0", "1.0.0"))
        write(self.root, "CLAUDE.md", "rules\n")
        git(self.root, "init", "-q", "-b", "main")
        self.commit()
        git(self.root, "switch", "-q", "-c", "work")

    def commit(self):
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", "x")

    def problems(self):
        self.commit()
        return changelog.check(self.root, "main")

    def test_a_change_projects_receive_needs_a_new_version(self):
        write(self.root, "CLAUDE.md", "new rules\n")
        problems = self.problems()
        self.assertEqual(len(problems), 1)
        self.assertIn("CLAUDE.md", problems[0])
        self.assertIn("1.0.0", problems[0])

    def test_a_kit_only_change_needs_no_new_version(self):
        write(self.root, "tools/kit/new.py", "")
        self.assertEqual(self.problems(), [])

    def test_a_new_version_with_all_four_parts_passes(self):
        write(self.root, "CLAUDE.md", "new rules\n")
        write(self.root, "README.md", "**Version 1.1.0**\n")
        write(self.root, "CHANGELOG.md", ENTRY)
        self.assertEqual(self.problems(), [])

    def test_a_new_version_without_a_section_fails(self):
        write(self.root, "README.md", "**Version 1.1.0**\n")
        self.assertIn("no section for 1.1.0", " ".join(self.problems()))

    def test_a_missing_or_empty_part_fails_and_is_named(self):
        write(self.root, "README.md", "**Version 1.1.0**\n")
        write(self.root, "CHANGELOG.md", ENTRY.replace("### Action needed\n- None.\n", "### Action needed\n")
              .replace("### How to check\n- Run it.\n", ""))
        problems = " ".join(self.problems())
        self.assertIn("Action needed", problems)
        self.assertIn("How to check", problems)
        self.assertNotIn("Behaviour changes", problems)

    def test_lowering_the_version_fails(self):
        write(self.root, "README.md", "**Version 0.9.0**\n")
        write(self.root, "CHANGELOG.md", ENTRY.replace("1.1.0", "0.9.0"))
        self.assertIn("lower", " ".join(self.problems()))

    def test_a_deleted_received_file_counts_as_a_change(self):
        (self.root / "CLAUDE.md").unlink()
        self.assertIn("CLAUDE.md", " ".join(self.problems()))


class ThisRepoTest(unittest.TestCase):
    def test_the_current_version_has_complete_notes(self):
        self.assertEqual(changelog.entry_problems((REPO / "CHANGELOG.md").read_text(encoding="utf-8"),
                                                  changelog.kit_version(REPO)), [])

    def test_setup_names_every_kit_only_file(self):
        """Setup copies by SETUP.md's list; a kit-only file missing there would land in projects."""
        setup = (REPO / "SETUP.md").read_text(encoding="utf-8")
        listed = [p for p in changelog.manifest(REPO)["kit_only"] if not p.startswith("docs/plans/")]
        self.assertEqual([p for p in listed if "`%s`" % p.rstrip("*") not in setup], [])


if __name__ == "__main__":
    unittest.main()
