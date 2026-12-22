"""Tests for board.py, against an in-memory fake of the `gh project` commands it uses.

The fake keeps a small project (fields, items, issues) and changes it the way GitHub would, so the
tests assert on the board's resulting state and the printed output, not on which commands ran.
Run: python3 -I -m unittest discover -s tools/github
"""

import io
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import board  # noqa: E402

REPO = "acme/widget"
CONFIG = {
    "owner": "acme",
    "repo": REPO,
    "project_number": 1,
    "project_title": "Widget",
    "status_field": "Status",
    "statuses": ["Todo", "In progress", "In review", "Done"],
}
OPTIONS = {"opt-todo": "Todo", "opt-prog": "In progress", "opt-rev": "In review", "opt-done": "Done"}


class FakeGh:
    """Just enough of `gh project …` (JSON output) to drive board.py."""

    def __init__(self, issues, on_board, status_field="Status"):
        self.issues = issues  # number -> {"title", "labels", "milestone"}
        self.items = {}  # item id -> {"number", "status", "repo"}
        self.status_field = status_field
        self.calls = 0
        for number, status in on_board.items():
            self.items[f"item-{number}"] = {"number": number, "status": status, "repo": REPO}

    def __call__(self, args):
        self.calls += 1
        verb = args[1]
        if verb == "view":
            return json.dumps({"id": "PVT_1", "number": 1, "title": "Widget"})
        if verb == "field-list":
            options = [{"id": oid, "name": name} for oid, name in OPTIONS.items()]
            return json.dumps(
                {
                    "fields": [
                        {"id": "fld-title", "name": "Title", "type": "ProjectV2Field"},
                        {
                            "id": "fld-status",
                            "name": self.status_field,
                            "type": "ProjectV2SingleSelectField",
                            "options": options,
                        },
                    ]
                }
            )
        if verb == "item-list":
            return json.dumps({"items": [self._item_json(iid, item) for iid, item in self.items.items()]})
        if verb == "item-add":
            number = int(_flag(args, "--url").rsplit("/", 1)[1])
            for iid, item in self.items.items():
                if item["number"] == number and item["repo"] == REPO:
                    return json.dumps({"id": iid})
            iid = f"item-{number}"
            self.items[iid] = {"number": number, "status": None, "repo": REPO}
            return json.dumps({"id": iid})
        if verb == "item-edit":
            assert _flag(args, "--project-id") == "PVT_1" and _flag(args, "--field-id") == "fld-status"
            self.items[_flag(args, "--id")]["status"] = OPTIONS[_flag(args, "--single-select-option-id")]
            return ""
        raise AssertionError(f"unexpected gh call: {args}")

    def status_of(self, number):
        return next((i["status"] for i in self.items.values() if i["number"] == number), "absent")

    def _item_json(self, iid, item):
        if item["number"] is None:  # a draft item: no issue behind it
            return {"id": iid, "title": "draft idea", "content": {"type": "DraftIssue", "title": "draft idea"}}
        issue = self.issues[item["number"]]
        data = {
            "id": iid,
            "title": issue["title"],
            "labels": issue["labels"],
            "repository": f"https://github.com/{item['repo']}",
            "content": {
                "type": "Issue",
                "number": item["number"],
                "title": issue["title"],
                "repository": item["repo"],
                "url": f"https://github.com/{item['repo']}/issues/{item['number']}",
            },
        }
        if item["status"] is not None:
            data["status"] = item["status"]
        if issue.get("milestone"):
            data["milestone"] = {"title": issue["milestone"]}
        return data


def _flag(args, name):
    return args[args.index(name) + 1]


def _issues():
    return {
        1: {
            "title": "Set up the repo",
            "labels": ["area:infra", "type:chore", "priority:P0"],
            "milestone": "Release 1",
        },
        2: {"title": "Add a record", "labels": ["area:app", "type:feature", "priority:P0"], "milestone": "Release 1"},
        3: {
            "title": "Health endpoint",
            "labels": ["area:backend", "type:feature", "priority:P1"],
            "milestone": "Release 2",
        },
        4: {"title": "Scanner", "labels": ["area:app", "type:feature", "priority:P0"], "milestone": None},
    }


def run(fake, *argv, config=CONFIG):
    out, err = io.StringIO(), io.StringIO()
    code = board.main(list(argv), run=fake, config=config, out=out, err=err)
    return code, out.getvalue(), err.getvalue()


class ListTest(unittest.TestCase):
    def test_lists_issues_in_status_order_then_number_with_labels_and_milestone(self):
        fake = FakeGh(_issues(), {3: "Todo", 1: "Done", 2: "In progress", 4: "Todo"})
        code, out, _ = run(fake, "list")
        self.assertEqual(code, 0)
        lines = out.strip().splitlines()
        self.assertEqual([line.split()[0] for line in lines], ["#3", "#4", "#2", "#1"])
        self.assertIn("In progress", lines[2])
        self.assertIn("Add a record", lines[2])
        self.assertIn("area:app, type:feature, priority:P0", lines[2])
        self.assertIn("(Release 1)", lines[2])
        self.assertNotIn("(", lines[1].split("]")[-1])  # #4 has no milestone

    def test_an_item_with_no_status_sorts_last_and_shows_as_no_status(self):
        fake = FakeGh(_issues(), {2: "Done", 3: None})
        _, out, _ = run(fake, "list")
        lines = out.strip().splitlines()
        self.assertEqual([line.split()[0] for line in lines], ["#2", "#3"])
        self.assertIn("No status", lines[1])

    def test_filters_by_status_case_insensitively(self):
        fake = FakeGh(_issues(), {1: "Done", 2: "In progress", 3: "Todo"})
        _, out, _ = run(fake, "list", "--status", "in progress")
        self.assertEqual([line.split()[0] for line in out.strip().splitlines()], ["#2"])

    def test_filters_by_label_and_milestone_together(self):
        fake = FakeGh(_issues(), {1: "Todo", 2: "Todo", 3: "Todo", 4: "Todo"})
        _, out, _ = run(fake, "list", "--label", "area:app", "--milestone", "release 1")
        self.assertEqual([line.split()[0] for line in out.strip().splitlines()], ["#2"])

    def test_skips_draft_items_and_other_repos_issues(self):
        fake = FakeGh(_issues(), {1: "Todo"})
        fake.items["draft"] = {"number": None, "status": "Todo", "repo": REPO}
        fake.items["other"] = {"number": 2, "status": "Todo", "repo": "acme/other"}
        _, out, _ = run(fake, "list")
        self.assertEqual([line.split()[0] for line in out.strip().splitlines()], ["#1"])

    def test_says_so_when_nothing_matches(self):
        fake = FakeGh(_issues(), {1: "Done"})
        code, out, _ = run(fake, "list", "--status", "Todo")
        self.assertEqual(code, 0)
        self.assertEqual(out.strip(), "No issues match.")


class MoveTest(unittest.TestCase):
    def test_moves_an_issue_on_the_board_matching_the_status_case_insensitively(self):
        fake = FakeGh(_issues(), {2: "In progress"})
        code, out, _ = run(fake, "move", "2", "in review")
        self.assertEqual(code, 0)
        self.assertEqual(fake.status_of(2), "In review")
        self.assertEqual(out.strip(), "#2 → In review")

    def test_adds_an_issue_missing_from_the_board_then_sets_its_status(self):
        fake = FakeGh(_issues(), {})
        code, _, _ = run(fake, "move", "3", "In progress")
        self.assertEqual(code, 0)
        self.assertEqual(fake.status_of(3), "In progress")

    def test_refuses_an_unknown_status_before_touching_the_board(self):
        fake = FakeGh(_issues(), {})
        code, _, err = run(fake, "move", "3", "Doing")
        self.assertEqual(code, 1)
        self.assertEqual(fake.status_of(3), "absent")
        self.assertEqual(fake.calls, 0)
        self.assertIn("Unknown status 'Doing'", err)
        self.assertIn("Todo, In progress, In review, Done", err)

    def test_refuses_a_status_the_board_lacks_and_names_the_boards_options(self):
        config = dict(CONFIG, statuses=["Todo", "Blocked"])
        fake = FakeGh(_issues(), {1: "Todo"})
        code, _, err = run(fake, "move", "1", "Blocked", config=config)
        self.assertEqual(code, 1)
        self.assertEqual(fake.status_of(1), "Todo")
        self.assertIn("The board has no 'Blocked' option", err)
        self.assertIn("Todo, In progress, In review, Done", err)

    def test_refuses_a_non_numeric_issue(self):
        fake = FakeGh(_issues(), {})
        code, _, err = run(fake, "move", "#x", "Todo")
        self.assertEqual(code, 2)  # argparse usage error
        self.assertEqual(fake.calls, 0)
        self.assertIn("invalid", err)


class AddTest(unittest.TestCase):
    def test_adds_an_issue_as_todo(self):
        fake = FakeGh(_issues(), {})
        code, out, _ = run(fake, "add", "4")
        self.assertEqual(code, 0)
        self.assertEqual(fake.status_of(4), "Todo")
        self.assertEqual(out.strip(), "#4 → Todo")

    def test_adding_an_issue_already_on_the_board_resets_nothing_but_its_status_to_todo(self):
        fake = FakeGh(_issues(), {4: "In progress"})
        run(fake, "add", "4")
        self.assertEqual(sum(1 for i in fake.items.values() if i["number"] == 4), 1)
        self.assertEqual(fake.status_of(4), "Todo")


class FailureTest(unittest.TestCase):
    def test_a_gh_failure_is_reported_without_a_traceback(self):
        def failing(args):
            raise board.BoardError("gh: your token is missing the 'project' scope")

        code, _, err = run(failing, "list")
        self.assertEqual(code, 1)
        self.assertEqual(err.strip(), "board: gh: your token is missing the 'project' scope")

    def test_a_board_without_the_status_field_is_reported(self):
        fake = FakeGh(_issues(), {1: "Todo"}, status_field="Stage")
        code, _, err = run(fake, "move", "1", "Done")
        self.assertEqual(code, 1)
        self.assertIn("no single-select field named 'Status'", err)

    def test_a_status_field_that_is_not_single_select_is_reported(self):
        fake = FakeGh(_issues(), {1: "Todo"})
        plain = fake.__call__

        def text_status_field(args):
            if args[1] == "field-list":
                return json.dumps({"fields": [{"id": "fld-status", "name": "Status", "type": "ProjectV2Field"}]})
            return plain(args)

        code, _, err = run(text_status_field, "move", "1", "Done")
        self.assertEqual(code, 1)
        self.assertEqual(fake.status_of(1), "Todo")
        self.assertIn("no single-select field named 'Status'", err)

    def test_an_unset_project_number_says_the_board_is_not_set_up(self):
        fake = FakeGh(_issues(), {})
        code, _, err = run(fake, "list", config=dict(CONFIG, project_number=None))
        self.assertEqual(code, 1)
        self.assertEqual(fake.calls, 0)
        self.assertIn("project_number is not set", err)

    def test_the_checked_in_config_has_every_key_and_the_four_statuses(self):
        config = board.load_config()
        self.assertEqual(
            set(config), {"owner", "repo", "project_number", "project_title", "status_field", "statuses"}
        )
        self.assertEqual(config["statuses"], ["Todo", "In progress", "In review", "Done"])


if __name__ == "__main__":
    unittest.main()
