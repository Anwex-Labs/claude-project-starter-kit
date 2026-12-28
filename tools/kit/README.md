# tools/kit

**Purpose.** Tooling for the starter kit itself. Projects never receive this folder.

**Responsibilities & boundaries.** Release notes and which files are the kit's own. The tools that projects
use are in `tools/agent/` and `tools/github/`.

**Public interface**

| Command | Does |
|---|---|
| `python3 -I tools/kit/changelog.py notes 1.7.1` | Prints a version's notes; the release workflow publishes them |
| `python3 -I tools/kit/changelog.py check origin/main` | Fails if the branch changes what projects receive without a new version and complete notes; runs on every PR |

**Data it owns.** `manifest.json`: `kit_only` lists the files projects never receive (`*` also crosses
folders). A new kit-only file goes there and in SETUP.md Step 0; a test compares the two.

**Configuration.** None. The version is the `**Version X.Y.Z**` line in the root README.

**Dependencies.** Python 3.9+ standard library, and `git`.

**Test.** `python3 -I -m unittest discover -s tools/kit`
