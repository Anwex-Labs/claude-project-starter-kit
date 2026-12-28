# Setup guide — instantiate this kit in a repo

This guide is written for a **Claude Code session** (a human can follow it too). Read it top
to bottom and execute it in the **target repository**. Goal: drop the kit's files in, replace
every `{{PLACEHOLDER}}` with real values gathered from the user, remove the guidance blocks,
and wire up the guardrails — leaving a repo whose every Claude Code session is governed by the
constitution and served by the three role agents.

> **Convention.** Placeholders look like `{{THIS}}`. Guidance meant only for setup (not for the
> final files) is wrapped in `<!-- SETUP: ... -->` HTML comments — **delete those comments**
> once you've acted on them, so the shipped `CLAUDE.md` and agents read cleanly.

> **Ask, don't assume — run this as an interview (Claude Code).** This is a collaborative
> setup, not an autopilot. At **every fill-in and every adaptation fork**, ask the user with
> `AskUserQuestion`: state the decision, offer 2–4 concrete options with a **recommended
> default** (mark it), and let **the user's choice win** — never silently impose the kit's
> defaults, especially on an existing repo. Batch related questions (don't fire one at a time),
> propose the sensible default so it's one tap, and only proceed on a default when you've
> inventoried the repo and the answer is unambiguous (e.g. the language is obvious from the
> files). If the user picks "just use good defaults", say which defaults you applied. When you
> finish, show the user the diff of what you changed before committing.

---

## Quick setup or full setup

If the user said "quick" (or "use good defaults"), use quick setup. If they didn't say, ask once: **Quick
(recommended)** or **Full**. Full setup is this guide as written. Quick setup is the same steps with the
questions cut to one round:

1. **Inventory the repo first** and infer all you can: name, stack, layout, layer names, test and lint
   commands, existing docs, GitHub owner and repo.
2. **Ask one `AskUserQuestion` round, at most four questions:**
   - what the project is, in a sentence (skip it if the PRD or README says);
   - "I found `<stack, layout, test command>`. Correct?" For an empty repo, ask for the stack instead;
   - which optional modules to keep (Step 1.6), recommending **none** unless its condition clearly holds;
   - any rule that must never be broken (§3.8) and any high-risk area (skip it if the PRD says). The default is no domain rule,
     and the high-risk list in Step 1.
3. **Use the recommended default for everything else:** the existing layout and names, or the layered
   modular monolith for an empty repo; coverage floor 90; a code prefix made from the project's name; the
   default model policy; the git user as reviewer.
4. **List every default you applied** in a short table with the final diff, so the user can change any.

Quick setup skips questions, never consent. Still ask before merging into or replacing an existing file,
renaming issues, changing GitHub settings, or committing. A kept module's own required questions are
asked too.

---

## The PRD comes first

The PRD (product requirements) answers much of the interview, so settle it before any other question and
setup runs only once. Look for one first (`docs/`, the README, an issue or link the user named), then ask,
as the first question in both quick and full setup:

- **I have one** — a file or pasted text. Convert it.
- **Write it now** — recommended for a new project. A short interview.
- **Skip for now** — recommended for a repo whose code already shows what it is. `/prd` can add it later
  and updates the affected rules then.

For the first two, follow `.claude/commands/prd.md` from the kit, steps 1–4, and save the approved PRD as
`docs/product/<project name>.md`. Then take these from it, and ask only about what it leaves open:

| PRD section | Decides |
|---|---|
| 1 Summary, 2 Users | Project name, tagline and description |
| 3 Scope, 10 Release order | `{{PROJECT_PHASING}}`, slice letters, roadmap, milestones |
| 6 Data and integrations | Database, other infrastructure |
| 7 Limits | Stack choices already made |
| 8 Rules that must never be broken | The domain-safety rule (Step 3) |
| 6 and 8 | High-risk areas and paths |
| 9 Look and feel | Whether to recommend `design-ui`, and its `{{LOOK_AND_FEEL}}` |

The PRD interview is separate from quick setup's one round of questions.

---

## Step 0 — Confirm scope, then copy the files in

1. Confirm with the user that you're setting the kit up in **this** repo (print the repo root).
2. Copy the kit's files (from `.starter-kit/`, if it was installed there) to the repo root, preserving
   structure: everything **except** what belongs to the kit itself, which is `README.md`, `SETUP.md`,
   `CHANGELOG.md`, `install.sh`, `LICENSE`, `.gitattributes`, `docs/GUIDE.md`, dated plans in `docs/plans/`
   (keep `_TEMPLATE.md`), `tools/kit/`, `.claude/commands/setup-kit.md`,
   `.github/workflows/kit-release.yml` and `.github/workflows/kit-check.yml`. If the kit was copied
   straight into the root instead, those files are removed in Step 6.
   Claude Code asks the user to approve writes to `.claude/` and `.pre-commit-config.yaml`. Tell them so
   first, and write those files early, while they are still there to answer. If a write is refused, stop
   and ask; don't look for another way to write it.
3. If the repo already has any of these files, **do not clobber** — show the diff and merge
   deliberately with the user (especially an existing `CLAUDE.md`, `settings.json`, or
   `pre-commit` config).

## Step 1 — Run the init interview

Gather the values below from the user (use `AskUserQuestion` for the forks; propose sensible
defaults, don't interrogate). Everything here maps to a placeholder in Step 2.

- **Project** — name, a one-line tagline, and a 2–4 sentence description of what it is and who
  it's for.
- **Tech stack** — primary language(+version), backend framework, frontend stack (or "none"),
  database, other infra (queue/cache/vector store/etc.), test framework(s).
- **Issue code prefix** — a short uppercase project code (e.g. `ABC`), and the roadmap or plan that
  already names slices, if any.
- **Repo layout** — where source modules live (`src/`, `apps/`, …) and where shared packages go.
- **Modules** — 3–6 example feature-module names for the project's domain.
- **Quality bar** — coverage floor (default **90**), lint/format tool, the run/test commands.
- **Domain safety invariants** — any non-negotiable, hardcoded correctness/safety rules the
  domain demands (e.g. for fintech: risk limits & audit trails; for healthcare: PII handling).
  If none, say so and you'll trim that rule (see Step 3).
- **Review/merge humans** — who approves and merges PRs.
- **Model policy and tiers** — keep the default (a tier per PR: the premium model plans and reviews
  high-risk work; Sonnet orchestrates every PR and builds, escalating to the premium model on a
  repeated miss) unless the user wants a change. Ask which kinds of work are **high-risk** (T3) and
  which **paths** bump a PR up a tier (default: auth, payments, schema migrations, crypto,
  concurrency).
- **Test commands for the runner** (Step 4) — the full-suite command, how to run one test file or
  class, where JUnit XML reports land (if the test tool can write them), any output that means a run
  has hung, and which commands are slow enough that agents must run them through the runner.

## Step 1.5 — Greenfield vs. existing project (adapt, don't impose)

This kit is **opinionated**. Two layers, treated differently:

- **Universal — adopt as-is (fits any codebase):** the process discipline — TDD, the
  documentation surfaces, security (Rule C), the abstraction bar, small atomic commits & small
  incremental PRs, the plan → build → review workflow, and the model policy. These do not
  depend on the project's structure.
- **Opinionated default — ADAPT to the project:** the concrete architecture (§3.1 layer
  names/module-vs-service organisation, §3.6 transport), the tech-stack table (§2), the doc
  taxonomy/paths (§5), and `{{REPO_LAYOUT}}`. These describe a layered modular monolith by
  default; make them match the project's real architecture.

### If the repo is greenfield
Adopt the defaults, fill the placeholders (Step 2), and you're done.

### If the repo already exists (has structure/stack/conventions)
Do **not** impose the default architecture on top of what's there. Instead:
1. **Inventory first.** Read the repo's real structure, language(s), test setup, build/hook
   tooling, and any existing `CLAUDE.md`, `AGENTS.md`, `README`, or documented conventions.
   Fill the placeholders with **what is already true** — do not invent a new layout.
2. **Adapt the opinionated rules to match.** Rewrite §3.1's layer names/organisation to the
   project's real architecture (MVC, hexagonal, Django/Rails apps, services, a library, a
   frontend app, a CLI — whatever it is), set `{{REPO_LAYOUT}}` and `{{PACKAGE_ROOT}}` to the
   actual paths, point §5's taxonomy at the repo's existing `docs/` layout, and mark N/A any
   rule that doesn't apply (e.g. §3.6 transport for a single app, or the DB-centric
   integration-test example for a project with no datastore). Keep every **principle**; change
   only the **shapes**.
3. **Reconcile, never clobber.** If the repo already has a `CLAUDE.md`, `.claude/settings.json`,
   a pre-commit/hook config, a PR template, or docs, **merge** with the user's sign-off and show
   the diff — don't overwrite. Keep the project's existing test framework, run commands, and
   lint/format tooling (fill the placeholders with those, don't swap them).
4. **Get explicit sign-off** on anything that changes an established convention before writing.

Notes:
- **Git hooks:** the kit uses `pre-commit`. If the ecosystem uses a different runner (husky,
  lefthook, …), adapt `.pre-commit-config.yaml` to that tool — keep the **intent**: a secret
  scan + lint/format on commit, and the test suite on push.
- **Several projects in one repo** (e.g. a mobile app in `app/` and a server in `backend/`): give §2 a
  column per project, §3.1 a layer flow per project (they meet only at their API), and Rule A's
  integration-test example per project; keep the coverage floor per project; give each project its
  own pinned toolchain (e.g. `uv`, FVM) and its own pre-commit hooks scoped with `files: ^<project>/`,
  so a push runs only the suites whose files changed. Pair it with the `versioning` module (Step 1.6).
- **Agent name:** `senior-full-stack-dev` is just a role name. If "full-stack" doesn't fit
  (e.g. a backend-only or frontend-only repo), rename the agent — the file, its `name:` field,
  and the `agent:` line in `.claude/commands/dev.md` must all match.

### Decisions to put to the user (ask each with `AskUserQuestion`)

Don't decide these for the user — surface each as a question with options + a recommended
default, then apply their answer. After inventorying the repo, ask (batched):

- **Architecture (§3.1).** "Your repo looks like `<observed layout>`. How should the constitution
  describe its architecture?" — options e.g. *(a) layered modular monolith (the kit default),
  (b) keep my existing layout & layer names: `<observed>` (recommended for an existing repo),
  (c) services / (d) library / (e) frontend app / (f) other — describe.* Rewrite §3.1 to the
  choice.
- **Layer names & flow.** If they keep a layered style: "Confirm your layer names and the
  one-directional flow" (e.g. `controller→service→dao→db`, or `route→handler→repo`, or MVC).
- **Rules that may not apply.** Ask to **keep / mark N/A / delete** each of: §3.6 transport
  (N/A for a single deployable), the §3.8 domain-safety rule (keep→rewrite for their domain,
  or delete), and the DB-centric integration-test example if there's no datastore.
- **Doc taxonomy (§5).** "Adopt `docs/{plans,features,architecture,learnings,product,roadmap}/`
  as-is, or map onto your existing docs layout at `<observed>`?"
- **Coverage floor & test framework.** "Coverage floor — keep 90%, or set another?" and confirm
  the detected `{{TEST_FRAMEWORK}}` / run commands rather than assuming.
- **Model policy (§8).** "Keep the default split (premium plans and reviews high-risk work,
  Sonnet orchestrates and builds, effort by tier), or change it?"
- **Existing-file conflicts.** For each of an existing `CLAUDE.md` / `settings.json` / hook
  config / PR template: "You already have `<file>` — merge the kit into it, keep yours, or
  replace it?" (default: merge; show the diff).
- **Git-hook runner & agent name** (the two notes above) — ask only if the inventory suggests a
  mismatch (non-`pre-commit` ecosystem; backend/frontend-only repo).

## Step 1.6 — Optional modules (ask which to keep)

Four modules came from the second project built with this kit. Each is optional: ask the user
(`AskUserQuestion`, `multiSelect: true`) which to keep, recommending each one whose condition
holds.

| Module | Recommend when | What it adds |
|---|---|---|
| `github-tracking` | The repo is on GitHub and the user wants agents to keep tasks current | Issues on a GitHub Project board as the single place for task state; agents create, move and comment on them |
| `versioning` | The repo ships releases, or holds several separately released projects | release-please per project, Conventional Commits, a merge-method rule |
| `graphify` | The codebase will outgrow a few files, and the user agrees to install graphify | A code knowledge graph that agents query before grepping and reading |
| `design-ui` | The project has a UI | Design system and theme first; every screen drawn on a Claude design canvas and approved before it is built |

**Markers.** A module's text sits between `MODULE <name>: BEGIN` and `MODULE <name>: END` markers
(`<!-- … -->` in Markdown, `# …` in YAML and shell). For a **kept** module, delete only the marker
lines (or the marker comments, where both sit on one line). For a **declined** module, delete
everything between its markers, the markers too, and the files and settings its section below
lists. Step 5's marker check must return nothing when you're done.

### `github-tracking`
Ask: the GitHub owner and repo; the Project board to use, or create one (title); the area labels
(one per project or major part, e.g. `area:app`, `area:backend`, `area:infra`, `area:docs`); the
milestones (releases or phases).

1. **The `project` scope.** Agents need it to read and move board items:
   `gh auth refresh -h github.com -s project`. It opens a browser, so ask the user to run it in a
   terminal of their own; don't run it for them.
2. **The board.** Reuse an existing Project if the user has one (`gh project list --owner <owner>`),
   else `gh project create --owner <owner> --title "<title>"` and `gh project link`. Its Status field
   needs the four statuses **Todo, In progress, In review, Done** (match the board's own spelling, and
   copy it into `board.json`). To add a missing option, read the field's options first and send
   **every existing option with its `id`** to `updateProjectV2Field`, plus the new one — without the
   ids, GitHub replaces the options, clearing every item's status and breaking the board's
   workflows. Leave the built-in workflows on (item added → Todo, closed or merged → Done); note in
   CLAUDE.md that they exist.
3. **Labels and milestones:** `gh label create … --force` for the area labels, `type:feature`,
   `type:bug`, `type:chore`, `type:decision` (and `type:design` with the `design-ui` module),
   `priority:P0`–`P2` and `blocked`; `gh api repos/<repo>/milestones -f title=…` per milestone.
4. **Fill** `tools/github/board.json` (`project_number` from the board's URL) and the issue forms'
   `{{PROJECT_NUMBER}}` and `{{AREA_NAMES}}` (`.github/ISSUE_TEMPLATE/`).
5. **Check it live:** `python3 -I tools/github/board.py list`, then file the setup itself as the
   first issue and `board.py move <n> "In progress"`.

Declined: delete `tools/github/`, `.claude/commands/board.md`, `.github/ISSUE_TEMPLATE/` (except
`config.yml` if wanted), the `tests-github-board` hook, and from `.claude/settings.json` the
`permissions.allow` list and the `gh issue|label|project … delete` deny entries.

### `versioning`
Ask: which directories are separately released projects (one, or several such as `app/` and
`backend/`), each one's release type (`python`, `dart`, `node`, `simple`, …), component and package
name; and the merge method — **rebase only** (recommended: every atomic commit lands on `main` and
release-please reads each) or **squash only** (one commit per PR, titled by the PR). Never merge
commits.

1. **Fill** `release-please-config.json` with one `packages` entry per project (path → release type,
   component, package name, `"initial-version": "0.1.0"`) and the manifest with each path at
   `"0.0.0"`. For a single project at the repo root use path `"."` and set
   `"include-component-in-tag": false`. Set each project's own version field to `0.0.0` (keep a
   build number, e.g. `0.0.0+1` for Dart). Without `initial-version` some release types (Dart) make
   the first release 1.0.0.
2. **Fill §6.2:** `{{VERSIONED_PROJECTS}}` / `{{VERSIONING_VERB}}` (e.g. "`app/` and `backend/`" /
   "are released independently", or "The project" / "is released"), and `{{MERGE_METHOD}}`.
3. **Repo settings** (ask before changing): allow only the chosen merge method
   (`gh api -X PATCH repos/<repo> -F allow_merge_commit=false -F allow_squash_merge=… -F
   allow_rebase_merge=…`); for squash, `squash_merge_commit_title=PR_TITLE`. Whether to delete head
   branches automatically is the user's call: on, GitHub retargets stacked PRs by itself; off, they
   are retargeted by hand (§6.2).
4. **Let Actions open PRs:** repo Settings → Actions → General → "Allow GitHub Actions to create and
   approve pull requests" (`gh api -X PUT repos/<repo>/actions/permissions/workflow -f
   default_workflow_permissions=read -F can_approve_pull_request_reviews=true`). An organization can
   forbid it for all its repos; then an org admin must allow it there first. The same switch lets
   workflows approve PRs, so say so when asking.
5. **Install the commit-msg hook:** `pre-commit install --hook-type commit-msg`.
6. **Release PRs:** after a release merges, release-please may leave another project's open release
   PR conflicting (both touch the manifest) and won't rebuild it while its notes are unchanged. Close
   it and delete its branch; the next push to `main` opens a fresh one.

Declined: delete `release-please-config.json`, `.release-please-manifest.json`,
`.github/workflows/release-please.yml` and the conventional-pre-commit hook.

### `graphify`
[graphify](https://pypi.org/project/graphifyy/) turns the repo into a queryable knowledge graph, so a
session reads a few-hundred-token subgraph instead of grepping and reading files. Ask: whether the user
will install it (agents never install it); **code only** (recommended: local AST, no model tokens,
nothing leaves the machine) or **include the docs** (docs are sent to the model: on the origin project
the first build cost about 165k input tokens, and each docs refresh costs again); one graph at the root
(recommended) or one per project; and whether to install its git hooks (recommended).

1. **Vet and pin.** The PyPI name (`graphifyy`, double y) is a stopgap, which is typosquat territory:
   confirm the PyPI page links the upstream repo, pin an exact version, and read what its PreToolUse
   hook runs (`graphify hook-guard`: version 0.9.97 only prints a hint, always exits 0, and blocks only
   with `--strict`). Set `PINNED_VERSION` in `tools/agent/graphify_check.py` and `{{GRAPHIFY_VERSION}}`
   in CLAUDE.md to it.
2. **The user installs it** (ask them; don't run it): `uv tool install graphifyy==<version>`.
3. **Project setup** (you, once it's installed): `graphify install --project` (the `/graphify` skill in
   `.claude/skills/graphify/`; commit it) and `graphify claude install`. The latter writes a CLAUDE.md
   section and PreToolUse hooks: the kit already carries both, so keep the kit's versions and remove
   any duplicate it added, and never keep an absolute home path in a committed hook (`$HOME` instead).
   Delete the `.graphify-bak` file it leaves.
4. **Ignore and build:** fill `{{GENERATED_CODE_PATHS}}` in `.graphifyignore`; then
   `graphify extract . --code-only` and `graphify cluster-only . --no-label --no-viz` (no model
   calls). Check that a query finds real code in each language (`graphify explain "<a class>"`).
5. **Git hooks** (the user's machine): `graphify hook install` adds post-commit, post-checkout,
   post-merge and post-rewrite hooks next to pre-commit's, and a union merge driver for `graph.json`
   (`.gitattributes`; commit it).
6. **Commit** `graphify-out/graph.json` and `GRAPH_REPORT.md` (only those; `.gitignore` handles the
   rest) as `chore: refresh the code graph`.
7. **Check the install check:** `python3 -I tools/agent/graphify_check.py` prints nothing; with
   `HOME=/nonexistent PATH=/usr/bin:/bin` it prints the instruction to ask the user.

Declined: delete `.graphifyignore`, `tools/agent/graphify_check.py` and its test, the graphify
`.gitignore` lines, and from `.claude/settings.json` the two `graphify hook-guard` PreToolUse hooks
and the `SessionStart` hook.

### `design-ui`
For any project with a UI. No UI is designed or built without a design system, and no screen without
an approved drawing (CLAUDE.md §6.3). The design system and the canvas are **Claude artifacts** (types
*Design System* and *Design*), which only the main session can open: subagents work from the copies
and notes in `docs/design/`. Ask: the existing design system and design canvas, if any (links), or
make them; the screen sizes (e.g. phone 390 × 844; web 1280–1440 wide, checked at phone width); the
UI paths (theme, shared components, feature screens); where the spec describes the look and feel.

1. **The design system first.** Use the user's (`Artifact` list with type "Design System"), or create
   one with Claude from the spec's look and feel: tokens for colour per theme, type, spacing, radius
   and size, the key components, voice, icons and motion, and how to map the tokens into the app's UI
   framework. The owner approves it.
2. **The canvas.** Use the user's Design canvas, or create one titled after the project; install the
   design system in it. Existing artboards stay as they are, marked **Drawn**, not **Approved**, until
   `/design` audits them.
3. **Copy the design system into the repo:** its `project/tokens.json` and `project/README.md` into
   `docs/design/system/`, with a first line noting the source link, version and date. Fill
   `docs/design/README.md`: the links, the design system's contents, one row per existing artboard
   (link `<canvas>#artboard-<name>`), and the spec's screens with no artboard yet.
4. **Fill** `{{DESIGN_CANVAS_URL}}`, `{{DESIGN_SYSTEM_URL}}`, `{{LOOK_AND_FEEL}}`, `{{SCREEN_SIZES}}`,
   `{{THEME_PATH}}`, `{{UI_COMPONENTS_PATH}}`, `{{FEATURE_UI_PATH}}` and `{{UI_LITERAL_EXAMPLES}}`.
5. **First UI work:** with the github-tracking module, file an issue "Implement the design system as
   the app theme and components": the theme for every theme in the tokens, fonts bundled, a test
   against `docs/design/system/tokens.json`, the components, and a check that fails on literal styles
   in feature code. Create the `type:design` label.

Declined: delete `.claude/commands/design.md`, `docs/design/`, and the two `(design-ui)` lines in
CLAUDE.md §5's taxonomy.

### Updating to a newer kit later
Not setup's job: `/update-kit` does it, from the record in Step 4.5. Never run setup again to update.

### Adding a module later
For `/setup-kit add <module>` in a repo that is already set up, with the kit downloaded again into
`.starter-kit/`. If the project's kit is older than the download (`version` in `.claude/kit.json`), run
`/update-kit` first. Do only this, never the rest of the guide:
1. From the kit, copy the module's files (its *Declined* line lists them) and the text between its markers
   into the same places in the repo's `CLAUDE.md`, agents, commands and config. The repo's own edits win.
2. Follow the module's section above and fill its placeholders, taking the project's values from `CLAUDE.md`.
3. In `.claude/kit.json`, add the module to `modules` and its answers to `values`. Leave `version` alone.
4. Run Step 5's placeholder, comment and marker checks, show the diff, and clear the setup files away as in
   Step 6 once the user agrees.

## Step 1.7 — Issue codes (CLAUDE.md §6)

Fill `{{CODE_PREFIX}}` and `docs/slices.md`, and say in the project's README and roadmap that issues are
named by code. On a repo that already has issues or plans:

1. Read the repo's instructions, plans and **every issue, open and closed**. Work out which letters and
   numbers are already used or reserved, and keep them.
2. Show the user a table of number, old title and new title **before renaming anything**. Include closed
   issues, list duplicate codes with how you would split them, and say which letters you added. **Wait for
   their OK.**
3. Rename the titles (`gh issue edit <n> --title …`) and change nothing else on the issues. Check that no
   code is used twice and no issue is left without one.
4. Don't rewrite old plans, merged PRs or existing branches.

## Step 2 — Placeholder reference (fill every one)

Replace across `CLAUDE.md`, the three agent files, the commands, `docs/learnings/` (`README.md` and
`DIGEST.md`), `docs/slices.md`, the PR, plan and issue templates, and the kept modules' files (Step 1.6). Grep the tree for `{{` afterward to prove none
remain.

| Placeholder | Meaning | Example |
|---|---|---|
| `{{PROJECT_NAME}}` | Project / product name | `NEXUS` |
| `{{PROJECT_TAGLINE}}` | One line: what it is | `AI-enabled geopolitical trading intelligence` |
| `{{PROJECT_DESCRIPTION}}` | 2–4 sentences: what/why/who | *(paragraph)* |
| `{{CODE_PREFIX}}` | Short uppercase project code that leads every issue code | `ABC` |
| `{{PROJECT_PHASING}}` | How the build is staged, if at all (phases/milestones) — or "N/A" | `six progressive phases; currently Phase 1` |
| `{{PRIMARY_LANGUAGE}}` | Backend language + version | `Python 3.11+` |
| `{{BACKEND_FRAMEWORK}}` | API/service framework | `FastAPI` |
| `{{FRONTEND_STACK}}` | Frontend stack, or `N/A` | `React + TypeScript + Tailwind` |
| `{{DATABASE}}` | Primary datastore | `PostgreSQL (+ TimescaleDB)` |
| `{{OTHER_INFRA}}` | Queue/cache/vector/etc., or `N/A` | `Celery + Redis` |
| `{{PACKAGING_INFRA}}` | Packaging / local infra, or `N/A` | `Docker + Docker Compose (local)` |
| `{{TEST_FRAMEWORK}}` | Test tooling | `pytest` (+ `Vitest` for FE) |
| `{{COVERAGE_FLOOR}}` | Min line coverage % | `90` |
| `{{LINT_FORMAT_TOOL}}` | Linter/formatter | `ruff` |
| `{{PACKAGE_MANAGER}}` | Dep/vuln tooling | `uv` / `pip-audit` |
| `{{REPO_LAYOUT}}` | Where modules live | `src/<module>/` or `apps/<app>/src/...` |
| `{{PACKAGE_ROOT}}` | Where shared packages live | `packages/` |
| `{{MODULE_EXAMPLES}}` | Domain module names | `ingestion, intelligence, execution` |
| `{{DOMAIN_SAFETY_RULE}}` | The domain's hardcoded invariants (§3) — or remove per Step 3 | `risk controls & 5-yr audit` |
| `{{REVIEW_HUMANS}}` | Who reviews/merges PRs | `Akash / Tandrima` |
| `{{HIGH_RISK_AREAS}}` | Kinds of work that are T3 (§8 tier table): a fresh reviewer runs on the premium model; the developer stays on Sonnet | `auth, payments, schema migrations, concurrency, crypto` |
| `{{RISKY_PATHS}}` | Paths whose change bumps a PR up a tier (§8) | `` `src/auth/`, `migrations/`, the deploy config `` |
| `{{GITHUB_OWNER}}`, `{{GITHUB_REPO}}` | *github-tracking:* the repo | `acme`, `widget` |
| `{{PROJECT_BOARD_TITLE}}`, `{{PROJECT_NUMBER}}` | *github-tracking:* the Project board | `Widget`, `1` |
| `{{AREA_LABELS}}`, `{{AREA_NAMES}}` | *github-tracking:* area labels (CLAUDE.md) and their names (issue forms) | `` `area:app` \| `area:backend` ``; `app, backend, infra, docs` |
| `{{MILESTONE_EXAMPLES}}` | *github-tracking:* the milestones | `Release 1` … `Release 4` |
| `{{VERSIONED_PROJECTS}}`, `{{VERSIONING_VERB}}` | *versioning:* what is released | `` `app/` and `backend/` ``, `are released independently` |
| `{{MERGE_METHOD}}` | *versioning:* the one allowed merge method | `Rebase-merge` |
| `{{PROJECT_PATH}}`, `{{RELEASE_TYPE}}`, `{{COMPONENT}}`, `{{PACKAGE_NAME}}` | *versioning:* each release-please package | `backend`, `python`, `backend`, `widget-backend` |
| `{{GRAPHIFY_VERSION}}` | *graphify:* the vetted, pinned version | `0.9.97` |
| `{{GENERATED_CODE_PATHS}}` | *graphify:* generated or vendored code to leave out | `app/ios/`, `app/android/` |
| `{{DESIGN_CANVAS_URL}}`, `{{DESIGN_SYSTEM_URL}}` | *design-ui:* the Claude artifacts | `https://claude.ai/artifact/…` |
| `{{LOOK_AND_FEEL}}` | *design-ui:* where the spec describes the look | `PRD → Look and feel` |
| `{{SCREEN_SIZES}}` | *design-ui:* artboard sizes | `phone size (390 × 844)` |
| `{{THEME_PATH}}`, `{{UI_COMPONENTS_PATH}}`, `{{FEATURE_UI_PATH}}` | *design-ui:* where the theme, shared components and screens live | `app/lib/core/theme/`, `app/lib/ui/`, `app/lib/features/` |
| `{{UI_LITERAL_EXAMPLES}}` | *design-ui:* what a literal style looks like in this stack | `` `Color(…)`, `TextStyle(fontSize: …)`, `EdgeInsets` numbers `` |

## Step 3 — Adapt the domain-specific rule

The constitution's architecture section carries one **domain-safety** rule (marked with a
`<!-- SETUP: domain-safety -->` comment). Do one of:
- **Rewrite** it for the project's real invariants (what must be hardcoded and never bypassed,
  and what must be audited), or
- **Delete** the rule and its Definition-of-Done checkbox if the domain has no such invariant.

Everything else in the constitution is universal — keep it.

## Step 4 — Wire the guardrails

1. **`.claude/settings.json`** — this ships with a `permissions.deny` list that blocks the agent
   from reading/writing secret & protected paths (`.env*`, `secrets/`, keys/certs, `.git/`) and
   from running `gh pr merge` (agents open PRs, humans merge). Merge it with any existing
   `settings.json`; keep the deny entries. Adjust the protected globs to the repo's real secret
   locations.
2. **Pre-commit** — the `.pre-commit-config.yaml` template runs a secret scan + lint/format on
   commit and the full suite on push (`runner.py prepush`, which runs `full_check` unless the runner
   already saw it pass on exactly the pushed tree). Replace the placeholder lint hook with the
   project's real tool, then: `pre-commit install && pre-commit install --hook-type pre-push`.
3. **PR template** — `.github/pull_request_template.md` mirrors the constitution's checklist.
4. **Branch protection** (optional, GitHub) — require ≥1 approving review on the default branch
   so the "humans merge, not agents" rule is enforced server-side too. Note it in the repo's
   own README.
5. **Usage guard and runner** (`tools/agent/`, CLAUDE.md §8). `settings.json` wires
   `tools/agent/guard.py` as a PreToolUse hook for `Read` and `Bash`. Everything needs `python3`
   (3.9+) and `git` on the PATH.
   - **`tools/agent/runner.json`:**
     - `full_check`: the full-suite command as a list, e.g. `["pytest", "-q"]` or
       `["npm", "test"]`. The pre-push hook runs it, so it must not be empty.
     - `junit_globs`: where JUnit XML reports land, relative to the repo root, e.g.
       `["reports/junit.xml"]` with `pytest --junitxml=reports/junit.xml`, or
       `["*/build/test-results/*/TEST-*.xml"]` for Gradle. With them, the runner prints counts and each
       failing assertion and can tell a killed mutant from a broken build. Without them, it prints the
       exit code and the output's last lines.
     - `stampable_args`: extra arguments that don't narrow the suite (e.g. a no-cache flag).
     - `hang_marker`: text in the output that means a run has hung (the runner kills it and reruns), or
       `""`.
   - **`tools/agent/guard.json` `runner_only`:** regexes for slow test commands that agents must run
     through the runner, anchored to the start of a command so a `grep` that names one is allowed,
     e.g. `"^\\s*(?:\\w+=\\S*\\s+)*pytest\\b"` or `"^\\s*npm (run )?test\\b"`. Ask the user: "Which
     test commands take more than a few seconds?" Leave it empty to enforce only the read, `cat`,
     `sleep` and stamp rules.
   - Keep the agent tools' tests in the pre-push hooks.
   - The agent tools run on the system `python3` (3.9+, standard library). If the project lints Python
     with a newer target, give `tools/` its own linter config pinned to 3.9 (e.g. a `tools/ruff.toml`
     with `target-version = "py39"`), or the linter rewrites `Optional[X]` as `X | None` and a hook
     crashes on 3.9 — and a crashing hook fails open on every tool call.
6. **Create the doc dirs** referenced by the constitution's taxonomy (§5): `docs/plans/` (keep
   `_TEMPLATE.md`), `docs/features/`, `docs/architecture/` (with `code-structure.md`),
   `docs/learnings/` (with `README.md` and `DIGEST.md`), plus `docs/product/` (the PRD, and `_TEMPLATE.md` for `/prd`) and
   `docs/roadmap/` (only if the build is staged). Remove the `docs/product/` and `docs/roadmap/`
   links at the top of `CLAUDE.md` if those don't apply to this project.

## Step 4.5 — Record what was installed

Write `.claude/kit.json`. Later updates need it to tell the project's own edits from the kit's text:

```json
{"version": "<the version in the kit's README>", "modules": ["graphify"], "values": {"PROJECT_NAME": "Widget"}}
```

- `modules`: the optional modules kept, `[]` for none.
- `values`: every placeholder filled in Step 2, with **exactly** the text put in the files. Use `""` for one whose
  rule was removed. Leave out the release-please ones (`{{PROJECT_PATH}}`, `{{RELEASE_TYPE}}`, `{{COMPONENT}}`,
  `{{PACKAGE_NAME}}`). These are names, paths and tools: never put a secret here.

## Step 5 — Verify

- **The record is complete:** `python3 -I .starter-kit/tools/kit/record.py` says so. If the kit was copied
  straight into the root, run `sh install.sh` first, which downloads an unfilled copy to check against.

- **No placeholders left in any copied file:**
  `grep -rnsE "\{\{[A-Z_]+\}\}" CLAUDE.md .claude/ docs/ .github/ tools/ .pre-commit-config.yaml .graphifyignore release-please-config.json .release-please-manifest.json`
  returns nothing.
- **No setup comments left:**
  `grep -rns "SETUP:" CLAUDE.md .claude/ docs/ .github/ tools/ .pre-commit-config.yaml .graphifyignore`
  returns nothing.
- **No module markers left:** `grep -rn "MODULE " CLAUDE.md .claude/ docs/ .github/ tools/ .pre-commit-config.yaml .gitignore .graphifyignore`
  returns nothing, and the files of every declined module are gone (Step 1.6).
- **Agents load:** the three agents appear in Claude Code's agent list with the right
  `model`/`effort` (architect `opus`/`xhigh`; code-reviewer `inherit`/`xhigh`;
  senior-full-stack-dev `sonnet`/`xhigh`).
- **Commands load:** `/kit-help`, `/update-kit`, `/prd`, `/architect`, `/dev`, `/review-changes` and `/orchestrate-pr` appear in the
  slash-command list (they come from `.claude/commands/`, not from the agents).
- **The guard works:** `python3 -I -m unittest discover -s tools/agent` passes, and
  `echo '{"tool_name":"Read","tool_input":{"file_path":"<a file over 48 KB>"}}' | python3 -I tools/agent/guard.py`
  exits 2 with a reason. If `runner_only` is filled, a listed command run directly exits 2 as well.
- **The runner works:** `python3 -I tools/agent/runner.py start . setup-1 -- <one fast test command>`
  prints the counts (or the tail) in one call, and `python3 -I tools/agent/runner.py check . setup-2`
  runs the full suite. `python3 -I tools/agent/usage_report.py` prints a table once a session has run.
- **Smoke test the loop:** run `/architect` on a tiny first task and confirm it writes a plan to
  `docs/plans/` following `_TEMPLATE.md` (including the PR-breakdown section).

## Step 6 — Commit it

Land the kit as its **own small, single-purpose commit/PR** (practicing the constitution):
"chore: adopt development constitution + role agents". Nothing else in that PR.

Before committing, clear the setup files away: show the user the list, and once they agree delete
`.starter-kit/`, `.claude/commands/setup-kit.md`, `.github/workflows/kit-release.yml` and
`.github/workflows/kit-check.yml`. If the kit was copied straight into the root, also delete its `SETUP.md`,
`install.sh`, `tools/kit/` and `docs/GUIDE.md`, and its `README.md`, `CHANGELOG.md` and `LICENSE` where they
are still the kit's own and not the project's.

Finish by telling the user to restart Claude Code and run `/kit-help`, which shows what they can do and what
to do next.

---

### The role agents (how they're used after setup)

- **`/kit-help`** → shows the commands this project has, how to use them and the next step.
- **`/update-kit`** → moves the project to the latest kit, or undoes the last update.
- **`/prd`** → writes the PRD with the user, or updates it and brings `CLAUDE.md` in line.
- **`/architect`** → produces a TDD-ordered plan in `docs/plans/` with an incremental PR
  breakdown. Runs on Opus at `xhigh`.
- **`/dev`** (or the `senior-full-stack-dev` agent) → implements a plan step-by-step under
  strict TDD, then the **`code-reviewer`** fires automatically. Dev runs on Sonnet, reviewer on the
  session model (Opus for T3), both at `xhigh` unless the PR's tier says otherwise.
- **`/review-changes`** → run the reviewer manually on the current diff.

The model split (premium plans/reviews, Sonnet builds) is documented in `CLAUDE.md §8` and
pinned in each agent's frontmatter. A user's explicit model choice always wins.

> **Agents ≠ slash commands.** An `.claude/agents/<name>.md` file does **not** by itself create
> a `/<name>` command — they're separate mechanisms. The kit ships **both**: the agents (the
> roles) *and* the `.claude/commands/*.md` files that wire `/architect`, `/dev`, and
> `/review-changes` to them. Copy both. If a command frontmatter field used here isn't
> supported by the installed Claude Code version, the fallback always works — invoke the agent
> by name (e.g. "use the `architect` subagent to plan X").
