# tools/kit

**Purpose.** Tooling for the starter kit itself. Projects never receive this folder.

**Responsibilities & boundaries.** Release notes, which files are the kit's own, and the record of what a
project installed. The tools that projects
use are in `tools/agent/` and `tools/github/`.

**Public interface**

| Command | Does |
|---|---|
| `python3 -I tools/kit/changelog.py notes 1.7.1` | Prints a version's notes; the release workflow publishes them |
| `python3 -I tools/kit/changelog.py check origin/main` | Fails if the branch changes what projects receive without a new version and complete notes; runs on every PR |
| `python3 -I .starter-kit/tools/kit/record.py` | Run in a project: checks `.claude/kit.json` after setup |

**Data it owns.** `manifest.json` (`*` also crosses folders):
- `kit_only`: files projects never receive. A new one goes here and in SETUP.md Step 0; a test compares them.
- `project_owned`: files that become the project's own content once set up, so updates leave them alone.
- `modules`: the files of each optional module.

**Configuration.** None. The version is the `**Version X.Y.Z**` line in the root README.

**Dependencies.** Python 3.9+ standard library, and `git`.

**Test.** `python3 -I -m unittest discover -s tools/kit`
