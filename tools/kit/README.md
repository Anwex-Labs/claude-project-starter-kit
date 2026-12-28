# tools/kit

**Purpose.** Tooling for the starter kit itself. Projects never receive this folder.

**Responsibilities & boundaries.** Release notes, which files are the kit's own, the record of what a
project installed, and moving a project to a newer version or back. The tools that projects
use are in `tools/agent/` and `tools/github/`.

**Public interface**

| Command | Does |
|---|---|
| `python3 -I tools/kit/changelog.py notes 1.7.1` | Prints a version's notes; the release workflow publishes them |
| `python3 -I tools/kit/changelog.py check origin/main` | Fails if the branch changes what projects receive without a new version and complete notes; runs on every PR |
| `python3 -I .starter-kit/tools/kit/record.py` | Run in a project: checks `.claude/kit.json` after setup |
| `… /update.py plan`, `undo`, `verify`, `apply` | Run in a project: previews an update or its reversal, checks it, writes and stages it |

**Data it owns.** `manifest.json` (`*` also crosses folders):
- `kit_only`: files projects never receive. A new one goes here and in SETUP.md Step 0; a test compares them.
- `project_owned`: files that become the project's own content once set up, so updates leave them alone.
- `modules`: the files of each optional module.

**How an update works.** `plan` downloads the version the project has, fills the project's answers into the old
and new kit, and merges the difference into copies in `.starter-kit/.update/files/` (`.claude/x` is
`dot-claude/x` there). A person or agent settles the conflicts in those copies. `apply` refuses leftover
conflict markers or placeholders, broken files and lost safety rules, then writes and stages everything on a
new branch, and puts it all back if a tool's test fails. `undo` is the same merge from the update commit back
to its parent. A project with no record is compared with every release to find its version.

**Configuration.** None. The version is the `**Version X.Y.Z**` line in the root README.

**Dependencies.** Python 3.9+ standard library, `git`, and for updates `curl` and `tar`.

**Test.** `python3 -I -m unittest discover -s tools/kit`
