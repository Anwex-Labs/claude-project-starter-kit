"""Tests for record.py: the checks on .claude/kit.json, which says what a project installed."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import record  # noqa: E402

REPO = Path(__file__).resolve().parents[2]

MANIFEST = {"kit_only": ["README.md", "tools/kit/*"],
            "project_owned": ["docs/learnings/*"],
            "modules": {"board": {"files": ["tools/github/*"]}, "ui": {"files": ["docs/design/*"]}}}
FILES = {
    "README.md": "**Version 1.2.0**\n{{NOT_COPIED}}\n",
    "tools/kit/manifest.json": json.dumps(MANIFEST),
    "CLAUDE.md": "# {{NAME}}\n<!-- MODULE ui: BEGIN -->\n{{CANVAS}}\n<!-- MODULE ui: END -->\n",
    "tools/github/board.json": '{"owner": "{{OWNER}}"}\n',
    "docs/learnings/README.md": "{{NAME}} {{DIARY}}\n",
}


class RecordTest(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.kit = Path(holder.name) / "kit"
        for path, text in FILES.items():
            target = self.kit / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding="utf-8")

    def problems(self, **changes):
        made = {"version": "1.2.0", "modules": [], "values": {"NAME": "Widget"}}
        made.update(changes)
        return record.problems(made, self.kit)

    def test_a_complete_record_passes(self):
        self.assertEqual(self.problems(), [])

    def test_only_kept_modules_and_received_files_need_values(self):
        self.assertEqual(record.placeholders(self.kit, []), {"NAME"})
        self.assertEqual(record.placeholders(self.kit, ["board", "ui"]), {"NAME", "OWNER", "CANVAS"})

    def test_a_missing_value_is_named(self):
        self.assertIn("OWNER", " ".join(self.problems(modules=["board"])))

    def test_an_unknown_value_is_named(self):
        self.assertIn("NMAE", " ".join(self.problems(values={"NAME": "Widget", "NMAE": "x"})))

    def test_an_unknown_module_is_named(self):
        self.assertIn("bord", " ".join(self.problems(modules=["bord"])))

    def test_the_version_must_be_the_kits(self):
        self.assertIn("1.2.0", " ".join(self.problems(version="1.1.0")))

    def test_wrong_shapes_are_reported_not_raised(self):
        self.assertTrue(record.problems([], self.kit))
        self.assertTrue(self.problems(modules="board"))
        self.assertTrue(self.problems(modules=[["board"]]))
        self.assertTrue(self.problems(values={"NAME": 3}))
        self.assertTrue(self.problems(version=None))


class FillTest(unittest.TestCase):
    TEXT = ("one\n<!-- MODULE a: BEGIN -->\n{{X}}\n<!-- MODULE a: END -->\nlist<!-- MODULE b: BEGIN -->, extra<!-- MODULE b: END -->.\n"
            "<!-- SETUP: two\nlines -->\nrev: v1   # SETUP: pin it\n  # MODULE b: BEGIN\n  hook\n  # MODULE b: END\n{{Y}}\n")

    def test_kept_modules_lose_only_their_markers(self):
        self.assertEqual(record.fill(self.TEXT, ["a", "b"], ["a", "b"], {"X": "x"}),
                         "one\nx\nlist, extra.\nrev: v1\n  hook\n{{Y}}\n")

    def test_declined_modules_lose_their_text(self):
        self.assertEqual(record.fill(self.TEXT, ["a", "b"], [], {"Y": r"\1"}), "one\nlist.\nrev: v1\n\\1\n")


class ThisRepoTest(unittest.TestCase):
    def test_every_module_in_the_files_is_in_the_manifest_and_every_pattern_matches(self):
        files = record.kit_files(REPO)
        manifest = record.manifest(REPO)
        marked = {name for text in files.values() for name in record.MODULE_NAME.findall(text.decode("utf-8", "ignore"))}
        self.assertEqual(marked - set(manifest["modules"]), set())
        patterns = manifest["project_owned"] + [p for m in manifest["modules"].values() for p in m["files"]]
        self.assertEqual([p for p in patterns if not any(record.matches(f, [p]) for f in files)], [])

    def test_setup_explains_every_placeholder_a_record_needs(self):
        setup = (REPO / "SETUP.md").read_text(encoding="utf-8")
        needed = record.placeholders(REPO, list(record.manifest(REPO)["modules"]))
        self.assertEqual([name for name in sorted(needed) if "{{%s}}" % name not in setup], [])


if __name__ == "__main__":
    unittest.main()
