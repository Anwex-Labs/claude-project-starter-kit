"""Tests for update.py: moving a project to a newer kit, and back, without losing its own changes.

Each test has a real git project set up from a small kit; only the download is replaced."""
import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import update  # noqa: E402

MANIFEST = json.dumps({"kit_only": ["README.md", "CHANGELOG.md", "tools/kit/*", ".claude/commands/setup-kit.md"],
                       "project_owned": ["docs/learnings/*"],
                       "modules": {"board": {"files": ["tools/github/*"]}}})
SETTINGS = {"permissions": {"deny": ["Read(.env)", "Bash(gh pr merge:*)"]},
            "hooks": {"PreToolUse": [{"matcher": "Read", "hooks": [{"type": "command", "command": "guard"}]}]}}
RULES = "# {{NAME}} rules\n\nrule one\n\nrule two\n\nrule three\n\nrule four\n"
OLD = {
    "README.md": "**Version 1.0.0**\n",
    "CHANGELOG.md": "## 1.0.0\n- First.\n",
    "tools/kit/manifest.json": MANIFEST,
    "CLAUDE.md": RULES,
    "agent.md": "You work on {{NAME}}.\nBe careful.\n",
    "guide.md": "Built with {{LANG}} by {{NAME}}.\n",
    "gone.md": "old file\n",
    "unwanted.md": "v1\n",
    ".claude/settings.json": json.dumps(SETTINGS, indent=2) + "\n",
    "docs/learnings/README.md": "log\n",
    "tools/github/board.py": "v = 1\n",
    "tools/agent/test_ok.py": "import unittest\n\n\nclass T(unittest.TestCase):\n    def test(self):\n        pass\n",
}
NEW = dict(OLD)
NEW.update({
    "README.md": "**Version 1.1.0**\n",
    "CHANGELOG.md": "## 1.1.0\n### Behaviour changes\n- Stricter now.\n\n" + OLD["CHANGELOG.md"],
    "CLAUDE.md": RULES.replace("rule four", "rule four, stricter"),
    "agent.md": OLD["agent.md"].replace("Be careful", "Be very careful"),
    "unwanted.md": "v2\n",
    "added.md": "Hello {{NAME}}\n",
    ".claude/settings.json": json.dumps({"permissions": {"deny": SETTINGS["permissions"]["deny"] + ["Bash(git push -f:*)"]},
                                         "hooks": SETTINGS["hooks"]}, indent=2) + "\n",
    "docs/learnings/README.md": "new template\n",
    "tools/github/board.py": "v = 2\n",
})
del NEW["gone.md"]
VALUES = {"NAME": "Widget", "LANG": "Python"}


def write(root, files):
    for path, text in files.items():
        target = Path(root) / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")


class UpdateCase(unittest.TestCase):
    old, new, recorded = OLD, NEW, True

    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.root = Path(holder.name).resolve() / "project"
        self.root.mkdir()
        self.kit = self.root / ".starter-kit"
        self.released = {"1.0.0": self.old}
        files = {p: t for p, t in self.old.items()
                 if p not in ("README.md", "CHANGELOG.md", "tools/kit/manifest.json") and not p.startswith("tools/github")}
        filled = {p: t.replace("{{NAME}}", "Widget").replace("{{LANG}}", "Python") for p, t in files.items()}
        if self.recorded:
            filled[".claude/kit.json"] = json.dumps({"version": "1.0.0", "modules": [], "values": VALUES})
        write(self.root, filled)
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.name", "t")
        self.git("config", "user.email", "t@example.com")
        self.commit("setup")
        write(self.kit, self.new)
        patcher = mock.patch.object(update, "download", self.fake_download)
        patcher.start()
        self.addCleanup(patcher.stop)

    def fake_download(self, version, target):
        if version not in self.released:
            return False
        write(target, self.released[version])
        return True

    def git(self, *args):
        done = subprocess.run(["git", *args], cwd=str(self.root), stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        self.assertEqual(done.returncode, 0, done.stdout.decode())
        return done.stdout.decode()

    def commit(self, message):
        self.git("add", "-A", "--", ":!.starter-kit")
        self.git("commit", "-q", "-m", message)

    def edit(self, path, old, new):
        text = self.read(path)
        self.assertIn(old, text)
        write(self.root, {path: text.replace(old, new)})
        self.commit("edit " + path)

    def read(self, path):
        return (self.root / path).read_text(encoding="utf-8")

    def staged(self, path):
        return self.kit / ".update/files" / update.staged_name(path)

    def run_update(self, *argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = update.main(list(argv), self.root, self.kit)
        return code, out.getvalue()

    def ok(self, *argv):
        code, out = self.run_update(*argv)
        self.assertEqual(code, 0, out)
        return out

    def refused(self, *argv):
        code, out = self.run_update(*argv)
        self.assertEqual(code, 1, out)
        return out

    def update_and_commit(self):
        self.ok("plan")
        self.ok("apply")
        self.git("commit", "-q", "-m", "chore: update starter kit")

    def tree(self, ref):
        return self.git("ls-tree", "-r", ref)


class PlanTest(UpdateCase):
    def test_the_preview_shows_the_notes_and_changes_nothing(self):
        before = self.git("status", "--porcelain", "--", ":!.starter-kit")
        out = self.ok("plan")
        self.assertIn("1.0.0 -> 1.1.0", out)
        self.assertIn("Stricter now.", out)
        self.assertNotIn("First.", out)
        self.assertEqual(self.git("status", "--porcelain", "--", ":!.starter-kit"), before)
        self.assertEqual(self.git("branch", "--show-current").strip(), "main")

    def test_already_up_to_date(self):
        write(self.kit, OLD)
        self.assertIn("up to date", self.ok("plan"))
        self.refused("apply")

    def test_an_older_kit_is_refused(self):
        write(self.kit, {"README.md": "**Version 0.9.0**\n"})
        self.assertIn("older", self.refused("plan"))

    def test_a_file_with_uncommitted_changes_is_refused(self):
        write(self.root, {"agent.md": "uncommitted\n"})
        self.assertIn("agent.md", self.refused("plan"))
        self.refused("apply")

    def test_uncommitted_changes_elsewhere_are_fine(self):
        write(self.root, {"gone.txt": "mine\n"})
        self.ok("plan")

    def test_a_file_git_ignores_is_refused_because_it_could_not_be_restored(self):
        write(self.root, {".gitignore": "added.md\n"})
        self.commit("ignore")
        self.assertIn("added.md", self.refused("plan"))

    def test_an_untracked_file_in_the_way_is_refused(self):
        write(self.root, {"added.md": "my own notes\n"})
        self.assertIn("added.md", self.refused("plan"))
        self.assertEqual(self.read("added.md"), "my own notes\n")

    def test_a_link_leading_out_of_the_project_is_refused(self):
        outside = self.root.parent / "outside.md"
        outside.write_text("outside\n")
        (self.root / "agent.md").unlink()
        os.symlink(str(outside), str(self.root / "agent.md"))
        self.commit("link")
        self.assertIn("agent.md", self.refused("plan"))
        self.assertEqual(outside.read_text(), "outside\n")

    def test_a_missing_old_version_is_reported(self):
        self.released.clear()
        self.assertIn("1.0.0", self.refused("plan"))

    def test_a_broken_record_is_reported(self):
        write(self.root, {".claude/kit.json": '{"version": "../../x"}'})
        self.commit("break")
        self.assertIn("kit.json", self.refused("plan"))


class NewAnswerTest(UpdateCase):
    def test_an_answer_the_new_version_needs_is_asked_for_and_recorded(self):
        write(self.kit, {"added.md": "Hello {{TEAM}}\n"})
        out = self.ok("plan")
        self.assertIn("Needs an answer", out)
        self.assertIn("  TEAM\n      used in added.md: Hello {{TEAM}}\n", out)
        self.assertNotIn("Needs an answer", self.ok("plan", "--value", "TEAM=Blue"))
        self.ok("apply")
        self.assertEqual(self.read("added.md"), "Hello Blue\n")
        self.assertEqual(json.loads(self.read(".claude/kit.json"))["values"]["TEAM"], "Blue")


class RetiredAnswerTest(UpdateCase):
    old = dict(OLD, **{"guide.md": "Built with {{RETIRED}}.\n"})
    new = dict(NEW, **{"guide.md": "Built by {{NAME}}.\n"})

    def test_a_blank_only_the_old_kit_had_is_not_asked_for(self):
        self.edit("guide.md", "Built with {{RETIRED}}.", "Built our way.")
        out = self.ok("plan")
        self.assertIn("Needs a decision", out)
        self.assertNotIn("Needs an answer", out)


class ApplyTest(UpdateCase):
    def test_each_kind_of_file(self):
        self.edit("CLAUDE.md", "rule one", "our own rule one")
        (self.root / "unwanted.md").unlink()
        write(self.root, {"docs/learnings/README.md": "what we learnt\n"})
        self.commit("ours")
        self.update_and_commit()
        rules = self.read("CLAUDE.md")
        self.assertIn("our own rule one", rules)
        self.assertIn("rule four, stricter", rules)
        self.assertIn("# Widget rules", rules)
        self.assertEqual(self.read("agent.md"), "You work on Widget.\nBe very careful.\n")
        self.assertEqual(self.read("added.md"), "Hello Widget\n")
        self.assertEqual(self.read("docs/learnings/README.md"), "what we learnt\n")
        for absent in ("gone.md", "unwanted.md", "tools/github/board.py", "CHANGELOG.md", "tools/kit/manifest.json"):
            self.assertFalse((self.root / absent).exists(), absent)
        made = json.loads(self.read(".claude/kit.json"))
        self.assertEqual((made["version"], made["updated_from"], made["values"]), ("1.1.0", "1.0.0", VALUES))

    def test_apply_stages_only_its_files_on_a_new_branch(self):
        write(self.root, {"other.txt": "unrelated\n"})
        self.ok("plan")
        self.ok("apply")
        self.assertEqual(self.git("branch", "--show-current").strip(), "chore/update-kit-1.1.0")
        staged = self.git("diff", "--cached", "--name-only").split()
        self.assertIn("agent.md", staged)
        self.assertNotIn("other.txt", staged)
        self.assertFalse([p for p in staged if p.startswith(".starter-kit")])

    def test_a_file_the_kit_removed_stays_if_edited(self):
        self.edit("gone.md", "old file", "our file")
        self.assertIn("gone.md", self.ok("plan"))
        self.ok("apply")
        self.assertEqual(self.read("gone.md"), "our file\n")

    def test_a_kept_module_is_updated(self):
        write(self.root, {"tools/github/board.py": "v = 1\n", ".claude/kit.json":
                          json.dumps({"version": "1.0.0", "modules": ["board"], "values": VALUES})})
        self.commit("board")
        self.update_and_commit()
        self.assertEqual(self.read("tools/github/board.py"), "v = 2\n")

    def test_a_skipped_file_is_left_alone(self):
        self.assertIn("agent.md", self.ok("plan", "--skip", "agent.md"))
        self.ok("apply")
        self.assertIn("Be careful.", self.read("agent.md"))
        self.assertIn("stricter", self.read("CLAUDE.md"))

    def test_settings_keep_both_sides_entries(self):
        self.edit(".claude/settings.json", '"Bash(gh pr merge:*)"', '"Bash(gh pr merge:*)",\n      "Read(ours/**)"')
        self.update_and_commit()
        self.assertEqual(json.loads(self.read(".claude/settings.json"))["permissions"]["deny"],
                         ["Read(.env)", "Bash(gh pr merge:*)", "Read(ours/**)", "Bash(git push -f:*)"])

    def test_a_safety_rule_the_kit_removed_is_announced(self):
        made = json.loads(NEW[".claude/settings.json"])
        made["permissions"]["deny"].remove("Read(.env)")
        write(self.kit, {".claude/settings.json": json.dumps(made)})
        self.assertIn("removes the safety rule Read(.env)", self.ok("plan"))
        self.ok("apply")

    def test_executable_files_stay_executable(self):
        write(self.kit, {"run.sh": "#!/bin/sh\n"})
        (self.kit / "run.sh").chmod(0o755)
        self.ok("plan")
        self.ok("apply")
        self.assertTrue(os.access(str(self.root / "run.sh"), os.X_OK))

    def test_a_commit_after_the_plan_needs_a_new_plan(self):
        self.ok("plan")
        self.edit("CLAUDE.md", "rule one", "late edit")
        self.assertIn("plan again", self.refused("apply"))
        self.assertIn("late edit", self.read("CLAUDE.md"))

    def test_other_staged_work_is_refused(self):
        self.ok("plan")
        write(self.root, {"other.txt": "x\n"})
        self.git("add", "other.txt")
        self.assertIn("staged", self.refused("apply"))

    def test_a_failing_tool_test_puts_everything_back(self):
        write(self.kit, {"tools/agent/test_ok.py": "raise SystemExit(3)\n"})
        self.ok("plan")
        before = self.tree("HEAD")
        self.assertIn("put back", self.refused("apply"))
        self.assertEqual(self.git("status", "--porcelain", "--", ":!.starter-kit").strip(), "")
        self.assertEqual(self.git("branch", "--show-current").strip(), "main")
        self.assertEqual(self.git("branch", "--list", "chore/*").strip(), "")
        self.assertEqual(self.tree("HEAD"), before)


class ConflictTest(UpdateCase):
    def setUp(self):
        super().setUp()
        self.edit("CLAUDE.md", "rule four", "rule four, our way")
        self.preview = self.ok("plan")

    def test_a_conflict_is_listed_and_blocks_until_resolved(self):
        self.assertIn("CLAUDE.md", self.preview)
        self.assertIn("<<<<<<<", self.staged("CLAUDE.md").read_text())
        self.assertIn("CLAUDE.md", self.refused("apply"))
        self.assertNotIn("<<<<<<<", self.read("CLAUDE.md"))
        self.staged("CLAUDE.md").write_text("# Widget rules\n\nrule four, our way and stricter\n")
        self.ok("apply")
        self.assertIn("our way and stricter", self.read("CLAUDE.md"))

    def test_a_file_resolved_to_our_own_text_is_not_counted(self):
        self.ok("plan")
        self.staged("CLAUDE.md").write_text(self.read("CLAUDE.md"))
        shown = self.ok("apply")
        staged = self.git("diff", "--cached", "--name-only").split()
        self.assertNotIn("CLAUDE.md", staged)
        self.assertIn("Staged %d files" % len(staged), shown)
        self.assertIn("Unchanged, because the merged text is the same as yours: CLAUDE.md", shown)
        self.assertNotIn("Deleted", shown)

    def test_a_line_of_ours_that_disappears_is_listed(self):
        self.staged("CLAUDE.md").write_text("# Widget rules\n\nrule four, stricter\n")
        self.assertIn("rule four, our way", self.ok("verify"))


class VerifyTest(UpdateCase):
    def setUp(self):
        super().setUp()
        self.edit(".claude/settings.json", '"Read(.env)"', '"Read(.env)",\n      "Read(ours/**)"')
        self.ok("plan")

    def settings(self, change):
        staged = self.staged(".claude/settings.json")
        made = json.loads(staged.read_text())
        change(made)
        staged.write_text(json.dumps(made))

    def test_a_dropped_safety_rule_is_refused(self):
        self.settings(lambda made: made["permissions"]["deny"].remove("Read(ours/**)"))
        self.assertIn("Read(ours/**)", self.refused("apply"))

    def test_a_dropped_hook_is_refused(self):
        self.settings(lambda made: made.pop("hooks"))
        self.assertIn("guard", self.refused("verify"))

    def test_invalid_json_is_refused(self):
        self.staged(".claude/settings.json").write_text("{")
        self.assertIn("settings.json", self.refused("verify"))

    def test_a_left_over_placeholder_is_refused(self):
        self.staged("added.md").write_text("Hello {{NAME}}\n")
        self.assertIn("{{NAME}}", self.refused("verify"))


class UndoTest(UpdateCase):
    def test_undo_restores_the_files_and_keeps_later_work(self):
        self.edit("CLAUDE.md", "rule one", "our own rule one")
        original = self.tree("HEAD")
        self.update_and_commit()
        write(self.root, {"feature.txt": "later\n"})
        self.commit("later")
        self.edit("CLAUDE.md", "rule two", "rule two, later edit")
        self.assertIn("1.1.0 -> 1.0.0", self.ok("undo"))
        self.ok("apply")
        self.git("commit", "-q", "-m", "chore: undo")
        self.assertEqual(self.read("feature.txt"), "later\n")
        self.assertIn("rule two, later edit", self.read("CLAUDE.md"))
        self.assertNotIn("stricter", self.read("CLAUDE.md"))
        ours = ("CLAUDE.md", "feature.txt")
        self.assertEqual([x for x in self.tree("HEAD").splitlines() if not x.endswith(ours)],
                         [x for x in original.splitlines() if not x.endswith(ours)])
        self.assertIn("1.0.0 -> 1.1.0", self.ok("plan"), "the update is offered again")

    def test_undo_works_after_the_update_was_merged_or_squashed(self):
        original = self.tree("HEAD")
        self.update_and_commit()
        self.git("switch", "-q", "main")
        self.git("merge", "-q", "--no-ff", "-m", "merge", "chore/update-kit-1.1.0")
        self.ok("undo")
        self.ok("apply")
        self.git("commit", "-q", "-m", "chore: undo")
        self.assertEqual(self.tree("HEAD"), original)

    def test_overlapping_later_edits_are_a_conflict(self):
        self.update_and_commit()
        self.edit("CLAUDE.md", "stricter", "stricter and ours")
        self.ok("undo")
        self.assertIn("CLAUDE.md", self.refused("apply"))

    def test_the_original_setup_is_never_undone(self):
        self.assertIn("no update", self.refused("undo"))

    def test_an_undone_update_is_not_undone_twice(self):
        self.update_and_commit()
        self.ok("undo")
        self.ok("apply")
        self.git("commit", "-q", "-m", "chore: undo")
        self.assertIn("no update", self.refused("undo"))


class CatchUpTest(UpdateCase):
    """A project set up before versions were recorded."""
    recorded = False

    def setUp(self):
        super().setUp()
        self.released["1.0.5"] = dict(NEW, **{"README.md": "**Version 1.0.5**\n"})
        write(self.kit, {"CHANGELOG.md": "## 1.1.0\n- now\n## 1.0.5\n- mid\n## 1.0.2\n- never tagged\n## 1.0.0\n- first\n"})

    def test_version_and_values_are_worked_out_from_the_files(self):
        self.edit("CLAUDE.md", "rule one", "our own rule one")
        self.assertIn("1.0.0 -> 1.1.0", self.ok("plan"))
        self.ok("apply")
        self.assertIn("our own rule one", self.read("CLAUDE.md"))
        self.assertIn("rule four, stricter", self.read("CLAUDE.md"))
        self.assertEqual(self.read("added.md"), "Hello Widget\n")
        made = json.loads(self.read(".claude/kit.json"))
        self.assertEqual((made["updated_from"], made["modules"], made["values"]), ("1.0.0", [], VALUES))

    def test_each_answer_shows_the_text_it_was_read_from(self):
        self.edit("guide.md", "Built with Python", "Built with each")
        shown = self.ok("plan")
        self.assertIn("LANG = each\n      read from guide.md: Built with each by Widget.\n", shown)

    def test_an_answer_seen_once_beside_another_must_be_confirmed(self):
        # "Built with {{LANG}} by {{NAME}}.": where one answer ends is a guess. NAME is confirmed by other files.
        shown = self.ok("plan")
        self.assertIn("Ask the user to confirm", shown)
        asked = shown.split("Ask the user to confirm")[1].split("\n\n")[0]
        self.assertIn("LANG = Python", asked)
        self.assertNotIn("NAME = Widget", asked)

    def test_a_given_answer_needs_no_confirming(self):
        self.assertNotIn("Ask the user to confirm", self.ok("plan", "--value", "LANG=Python"))

    def test_only_the_text_around_a_long_line_is_shown(self):
        self.edit("guide.md", "Built with Python", "Built with " + "Python and more " * 40)
        line = next(l for l in self.ok("plan").splitlines() if "read from guide.md: " in l)
        self.assertIn("Built with Python and more", line)
        self.assertLess(len(line), 200)

    def test_an_answer_that_was_given_has_no_source(self):
        shown = self.ok("plan", "--value", "LANG=Go")
        self.assertIn("  LANG = Go\n", shown)
        self.assertNotIn("  LANG = Go\n      read from", shown)

    def test_ties_and_sources_do_not_depend_on_the_order_files_are_listed(self):
        write(self.root, {"z.md": "Uses Zig here.\n", "b.md": "Uses Ada here.\n"})
        blanks = {"z.md": b"Uses {{LANG}} here.\n", "b.md": b"Uses {{LANG}} here.\n"}
        backwards = dict(reversed(list(blanks.items())))
        expected = {"LANG": ("Ada", "b.md: Uses Ada here.", False)}
        self.assertEqual(update.infer_values(self.root, [blanks]), expected)
        self.assertEqual(update.infer_values(self.root, [backwards]), expected)

    def test_a_release_with_more_files_can_be_the_closest(self):
        extra = {"tool%d.md" % n: "line a\nline b\nline c\n" for n in range(9)}
        self.released["1.0.5"].update(extra, **{"not-kept.md": "x\ny\n"})
        write(self.root, extra)
        write(self.root, {"CLAUDE.md": NEW["CLAUDE.md"].replace("{{NAME}}", "Widget")})
        self.commit("set up from 1.0.5")
        self.assertIn("1.0.5 -> 1.1.0", self.ok("plan"))

    def test_an_unedited_file_from_another_release_is_replaced_not_merged(self):
        write(self.root, {"unwanted.md": "v1.5\n"})
        self.commit("a copy from 1.0.5")
        self.released["1.0.5"]["unwanted.md"] = "v1.5\n"
        self.assertNotIn("Needs a decision", self.ok("plan"))
        self.assertEqual(self.staged("unwanted.md").read_text(), "v2\n")

    def test_kit_files_the_project_lacks_are_named_not_added(self):
        (self.root / "guide.md").unlink()
        self.commit("no guide")
        self.assertIn("guide.md: the kit has this", self.ok("plan"))
        self.assertFalse(self.staged("guide.md").exists())

    def test_a_catch_up_can_be_undone(self):
        original = self.tree("HEAD")
        self.update_and_commit()
        self.ok("undo")
        self.ok("apply")
        self.git("commit", "-q", "-m", "chore: undo")
        self.assertEqual(self.tree("HEAD"), original)

    def test_a_project_without_the_kit_is_refused(self):
        self.git("rm", "-q", "-r", ".")
        write(self.root, {"main.py": "print()\n"})
        self.commit("other project")
        self.assertIn("/setup-kit", self.refused("plan"))

    def test_values_can_be_given(self):
        self.ok("plan", "--value", "NAME=Gadget")
        self.assertEqual(self.staged("added.md").read_text(), "Hello Gadget\n")

    def test_a_file_the_install_script_left_untracked_is_adopted(self):
        write(self.root, {"added.md": "Hello Widget\n", ".claude/commands/setup-kit.md": "setup\n"})
        write(self.kit, {".claude/commands/setup-kit.md": "setup\n"})
        self.ok("plan")
        self.assertIn("Deleted .claude/commands/setup-kit.md", self.ok("apply"))
        self.assertIn("added.md", self.git("diff", "--cached", "--name-only"))
        self.assertFalse((self.root / ".claude/commands/setup-kit.md").exists())


class MergeJsonTest(unittest.TestCase):
    def merge(self, base, mine, new):
        notes = []
        return update.merge_json(base, mine, new, "", notes), notes

    def test_lists_take_both_sides_additions_and_the_kits_removals(self):
        self.assertEqual(self.merge([1, 2], [1, 2, 3], [2, 4]), ([2, 3, 4], []))

    def test_what_the_project_removed_stays_removed(self):
        self.assertEqual(self.merge({"a": 1, "b": 1}, {"a": 1}, {"a": 1, "b": 1, "c": 1})[0], {"a": 1, "c": 1})

    def test_a_clash_keeps_the_projects_value_and_says_so(self):
        merged, notes = self.merge({"a": 1}, {"a": 2}, {"a": 3})
        self.assertEqual(merged, {"a": 2})
        self.assertIn("a", notes[0])


class DownloadTest(unittest.TestCase):
    def test_only_a_version_number_is_ever_downloaded(self):
        with self.assertRaises(update.Refused):
            update.download("../evil", Path("/nonexistent"))


if __name__ == "__main__":
    unittest.main()
