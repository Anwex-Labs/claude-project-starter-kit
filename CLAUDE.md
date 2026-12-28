# {{PROJECT_NAME}} — Development Constitution

This file is the source of truth for **how** we build {{PROJECT_NAME}}. It is loaded into
every Claude Code session. Read it before writing code, planning, or reviewing. Rules here
are non-negotiable unless the user explicitly overrides them for a task.

<!-- SETUP: point these two links at the project's real product spec and roadmap, or remove
     any that don't exist yet. -->
Product spec (PRD) lives in `docs/product/{{PROJECT_NAME}}.md`; `/prd` writes and updates it. Cite its
IDs as the PRD writes them (`R1` and `AC1.1` in the kit's format).
Phase-by-phase build plan lives in `docs/roadmap/`.
<!-- MODULE design-ui: BEGIN -->
Screens are designed first on the **design canvas** ({{DESIGN_CANVAS_URL}}) with the **design
system** ({{DESIGN_SYSTEM_URL}}); `docs/design/README.md` is the repo's index of them (§6.3).
<!-- MODULE design-ui: END -->

---

## 1. What we are building

{{PROJECT_NAME}} is {{PROJECT_TAGLINE}}. {{PROJECT_DESCRIPTION}}
<!-- SETUP: if the build is staged, describe it; else delete this sentence. -->
It is built as {{PROJECT_PHASING}}.

## 2. Tech stack

| Concern            | Choice                     |
|--------------------|----------------------------|
| Language (backend) | {{PRIMARY_LANGUAGE}}       |
| API layer          | {{BACKEND_FRAMEWORK}}      |
| Database           | {{DATABASE}}               |
| Other infra        | {{OTHER_INFRA}}            |
| Frontend           | {{FRONTEND_STACK}}         |
| Packaging / infra  | {{PACKAGING_INFRA}}       |
| Testing            | {{TEST_FRAMEWORK}}         |

Do not introduce a new framework, database, or heavy dependency without an architect plan
that justifies it against these defaults.

## 3. Architecture rules (cross-cutting)

> **Universal vs. project-specific.** The *principles* in this section are universal and hold
> for any codebase: clear module boundaries with no cross-layer reaching, one canonical schema
> at boundaries, shared code in packages (never copied), config-by-variability, observability,
> and simplicity over abstraction. The *concrete shapes* — the exact layer names, whether it's
> a monolith or services, the transport, the packaging — are a **default (a layered modular
> monolith) that you adapt at setup to this project's real architecture**. Rules marked
> "adapt" below were reconciled with the existing structure during setup; keep the principle,
> match the shape to the repo.

1. **Modular, layered architecture.**
   <!-- SETUP: adapt — describe THIS project's real architecture and layer names. The default
        below is a layered modular monolith; if the project is services, a library, a frontend
        app, a CLI, or uses different layer names (MVC, hexagonal, Django apps, …), rewrite this
        to match — but keep the two principles: modules organised by feature with clear
        ownership, and a one-directional layer flow where a layer calls only the one below it. -->
   Default: one repo, one deployable, organised by **feature module** (e.g. {{MODULE_EXAMPLES}}),
   not by technical layer. Each module owns its models, services, adapters, API, and tests.
   **Within** a module, code flows through explicit layers — **controller/handler → service →
   dao → db** — each calling only the layer directly below. Business logic lives in the service
   layer; controllers/handlers do I/O and validation only; daos do persistence only. No
   controller reaches into a dao, no data-access in a service, no business logic in a dao.
2. **Abstraction first (at service boundaries).** Every external dependency (data source,
   third-party API, provider, model, broker) sits behind an abstract interface. Swapping a
   provider must require only a new implementation class — never a change to core logic.
3. **One canonical internal schema.** Data crossing a module boundary is normalised to a
   shared, versioned schema before entering the pipeline — not passed around in raw
   source-specific shapes.
4. **Shared code lives in packages, not copies.** Common helpers, utilities, and cross-cutting
   functions are never copy-pasted between modules. They live in versioned, reusable packages
   under `{{PACKAGE_ROOT}}`. The moment a helper is needed by a second module, promote it to a
   shared package rather than duplicating it.
5. **Configuration-driven — env or DB by variability.** Thresholds, params, and limits are
   never hardcoded. Choose the store by how the value varies: **static, environment-specific,
   or secret → env config** (typed settings); **runtime-varying, per-user, or operationally
   tuned → the database** (with an audit trail on change). Pick deliberately and document it
   in the module README.
6. **Typed, schema-first service-to-service transport.**
   <!-- SETUP: adapt — applies only to systems with multiple internal services / high-fan-out
        internal paths. For a single app, a library, a CLI, or a frontend, mark this N/A. -->
   When services communicate on high-volume or high-fan-out internal paths, use a **defined,
   versioned schema and an efficient wire format** (e.g. Protobuf/Avro over gRPC), not ad-hoc
   JSON-over-HTTP. Plain REST/JSON stays fine for the external/browser-facing API. (N/A for a
   single-deployable project.)
7. **Observability from day one.** Every component emits structured (JSON) logs; every
   significant operation is recorded and auditable from logs alone.
8. **Domain safety & correctness invariants.**
   <!-- SETUP: domain-safety — rewrite this for the project's real invariants, or DELETE this
        rule (and its Definition-of-Done checkbox in §7) if the domain has none. -->
   {{DOMAIN_SAFETY_RULE}} These invariants are **hardcoded and cannot be disabled by config or
   by model output**; every action that touches them is written to an immutable audit trail.
9. **Simplicity over abstraction — do not over-engineer.** The default is simple, clean,
   readable, concrete code. Modular and extensible, but never abstraction hell.

### The abstraction bar (read this before adding an interface)

Abstraction earns its place at **service boundaries we genuinely swap** — external providers,
data sources, models, brokers. That is where interfaces are mandatory.

Everywhere else, prefer the concrete thing:

- **Do not** add an interface/abstract base/factory/wrapper for a class, function, or module
  that has exactly one implementation and no imminent second one on the roadmap.
- **YAGNI.** Build for the requirement in front of you, not a hypothetical future. Introduce
  indirection when the second implementation actually arrives, not before.
- **No premature optimisation.** Write the clear version first; optimise only what a
  measurement shows is too slow.
- Plain functions and concrete classes beat layers of indirection. A reader should follow a
  call path without chasing through five abstractions.

Both the architect (in plans) and the developer (in code) apply this bar. Any added
abstraction must justify itself against this rule.

## 4. The three non-negotiable process rules

### Rule A — TDD is mandatory
No production code is written before a failing test that specifies it. Follow
**Red → Green → Refactor**:

1. **Red** — write the smallest test that expresses the next behaviour; run it; watch it fail
   for the right reason.
2. **Green** — write the minimum code to make it pass.
3. **Refactor** — clean up with the test staying green.

- **Two test levels, both required:** **unit** (pure logic/transformations, fast, no I/O) and
  **integration** (flows across layers/modules, controller → service → dao → db, adapters
  against real or faked externals). Most non-trivial changes need both.
- Every product acceptance criterion maps to at least one automated test.

**Coverage is a floor, not the goal — ≥ {{COVERAGE_FLOOR}}%.** The push hook fails below it.
But **{{COVERAGE_FLOOR}}% of meaningless tests is a failure, not a pass.** Never write a test
just to move the number.

**What "meaningful" means:**
- **Assert observable behaviour/outcomes** through public interfaces — the returned value, the
  persisted row, the emitted event, the HTTP response — not that a line ran or a mock was
  called.
- **Integration tests exercise real collaborators** — prefer a real ephemeral datastore (e.g.
  testcontainers) over mocking the dao; test the actual path. Mock only true external
  boundaries, and assert on the resulting behaviour, not on the mock.
- **Cover the paths that matter:** happy path, **failure and edge cases** (bad input, outage,
  boundary values, empty/oversized payloads), and every acceptance criterion.
- **Test behaviour, not implementation** — tests should survive a behaviour-preserving refactor.

**Forbidden (the reviewer rejects these):** assertion-free "smoke" tests counted as coverage;
`assert True` / `assert x is not None` as the only assertion; asserting a mock was called
instead of the real effect; over-mocking that verifies nothing real; tests that merely restate
the implementation.

### Rule B — Documentation is mandatory
Every change that adds or alters behaviour updates docs **in the same unit of work**:

| Surface | Where | When |
|---|---|---|
| **Inline** | Docstrings & comments in the code | Always — every public module, class, function |
| **Module README** | `README.md` in each module dir | Every module — created with it, updated on change |
| **Feature (product) doc** | `docs/features/<feature>.md` | Every feature — what it does for the user + behaviour |
| **Architecture docs** | `docs/architecture/` | New component, boundary, or design decision |
| **Code-structure** | `docs/architecture/code-structure.md` | New/moved module or package |
| **Learnings** | `docs/learnings/README.md` | End of every session/task |
| **Project README** | root `README.md` | Setup, run, test, module map — kept current |

A module or feature without its docs is **incomplete**. Docs are reviewed like code: the
`code-reviewer` treats a missing/stale README, product doc, or docstring as a blocker. Each
module README states, in order: Purpose · Responsibilities & boundaries · Public interface ·
Data it owns · Configuration · Dependencies · How to run & test.

### Rule C — Security is built in
Every change is threat-aware and introduces no security issues. When in doubt, **fail closed.**

- **Secrets & credentials.** Never hardcode, commit, or log secrets/keys/tokens — load from
  env / secret store via typed settings. Least-privilege credentials; keep any
  sensitive/production credentials separate.
- **Protected paths.** Never read, print, copy, or write secret/credential material — `.env*`,
  `secrets/`, key/certificate files, and `.git/` internals. Defence is layered: `.gitignore`,
  the pre-commit secret scan, and the `.claude/settings.json` deny-list. Never bypass via Bash
  (`cat`/`echo`/redirection) or `git add -f`. Commit only `*.example` templates.
- **Untrusted input (all external data is untrusted).** Validate and type every external input
  at the boundary — request params, ingested payloads, and **model/LLM outputs** — before use.
  Never `eval`/exec or shell-interpolate untrusted data. Treat any content flowing into an LLM
  as a **prompt-injection** vector; model output must never directly trigger a
  privileged/irreversible action without passing the hardcoded safety checks.
- **Data store.** Parameterised queries / ORM only — never build queries by string
  concatenation. Least-privilege DB roles. Every schema change via migration.
- **API & multi-user.** Endpoints authenticate and deny by default; enforce tenant isolation /
  RBAC; never leak internals, secrets, or PII in responses/errors; rate-limit public endpoints.
- **Dependencies.** Pin versions; vet before adding; keep the footprint minimal. Run a
  vulnerability scan (e.g. `{{PACKAGE_MANAGER}}` audit) as part of the suite — a known-vuln
  dependency is a blocker.

Apply security proportionately (the abstraction bar still holds) — but never skip the boundary
checks above.

## 5. Documentation taxonomy

```
README.md                  # PROJECT readme: setup, run, test, module map
docs/
  product/                 # product spec / PRD (product source of truth)
  roadmap/                 # phase-by-phase build plans (if staged)
  architecture/            # system design notes, boundaries, code-structure.md
  features/                # one PRODUCT doc per feature: what/why, behaviour, API, config
  slices.md                # what each slice letter means (§6, Issue codes)
  plans/                   # architect output — one dated plan per task (_TEMPLATE.md)
  design/README.md         # (design-ui) index of the design canvas: screens, states, approval
  design/system/           # (design-ui) copy of the design system: tokens.json + rules (never hand-edited)
  learnings/               # running ledger of decisions & gotchas for future sessions
{{REPO_LAYOUT}}
  <module>/README.md       # MODULE readme, co-located with the code it documents
```

## 6. Workflow for any new development

<!-- MODULE github-tracking: BEGIN -->
Before step 1: **Track** — every unit of work has a GitHub issue on the project board (§6.1) before
it starts. Work that arrives without one gets one.
<!-- MODULE github-tracking: END -->

<!-- MODULE design-ui: BEGIN -->
Before step 1, for UI work: **Design** — the design system and the app's theme come first, and every
token or component the work needs must be in the design system. Every screen, state and UI detail the
work needs must exist on the design canvas, built from the design system, and be **approved by the
owner**. Missing ones are drawn there first, with Claude, through `/design` (§6.3).
<!-- MODULE design-ui: END -->

1. **Plan** — invoke the architect (`/architect` or the `architect` sub-agent). It produces a
   documented plan in `docs/plans/` following `docs/plans/_TEMPLATE.md`, including a
   TDD-ordered step list, the documentation updates required, and an **incremental PR
   breakdown** — how the work splits into a sequence of small, independently reviewable PRs
   (per *Commit & PR sizing* below)<!-- MODULE github-tracking: BEGIN -->, with **one issue per PR row**<!-- MODULE github-tracking: END -->. The architect designs the work to ship in small
   increments **from the outset**; sizing is a planning-time concern, not bolted on after.
2. **Implement** — follow the plan, TDD each step (Red → Green → Refactor). Use `/dev`.
3. **Document** — update every documentation surface as you go.
4. **Review** — the `code-reviewer` fires automatically after the developer (end of the `/dev`
   flow) and produces a compact report. Address its blockers before merge. Run it manually
   anytime with `/review-changes`.
5. **Capture learnings** — append to `docs/learnings/README.md` before finishing.
6. **Open a PR** using `.github/pull_request_template.md`; complete every checklist item.
   **Agents open PRs but never merge them.** Every PR needs **≥1 approving human review**;
   a human ({{REVIEW_HUMANS}}) reviews, approves, and merges. Agents are blocked from
   `gh pr merge` via `.claude/settings.json`; branch protection should require the approval
   server-side too.
<!-- MODULE github-tracking: BEGIN -->
   The PR body says `Closes #<issue> (<code>)`, and the issue moves to **In review**.
<!-- MODULE github-tracking: END -->

<!-- MODULE github-tracking: BEGIN -->
### 6.1 Tracking work in GitHub (issues + the project board)

GitHub is the single place for task state — not plan files, not TODO comments, not memory.
Repo `{{GITHUB_OWNER}}/{{GITHUB_REPO}}`; board **"{{PROJECT_BOARD_TITLE}}"** (a GitHub Project);
settings in `tools/github/board.json`. Use the helper — it resolves the board's IDs for you:

```bash
python3 -I tools/github/board.py list [--status "In progress"] [--label area:<area>] [--milestone "<milestone>"]
python3 -I tools/github/board.py move <issue> "<Todo|In progress|In review|Done>"   # adds to board if missing
python3 -I tools/github/board.py add <issue>                                         # add as Todo
```

- **Issue = one PR-sized unit of work.** Title is its code, then plain words (§6, *Issue codes*); body has *Context*, *Acceptance
  criteria* (checkboxes, citing the spec's requirement IDs), *Plan* link, and *Out of scope*. A
  larger feature gets a parent issue whose body lists its slice issues as a task list.
- **Labels — always set all three kinds:** area ({{AREA_LABELS}}); type (`type:feature` |
  `type:bug` | `type:chore` | `type:decision`); priority (`priority:P0` | `priority:P1` |
  `priority:P2`). Add `blocked` with a comment saying on what.
- **Milestone** = the release or phase it ships in ({{MILESTONE_EXAMPLES}}).
- **Create** with `gh issue create --repo {{GITHUB_OWNER}}/{{GITHUB_REPO}} --title … --body-file …
  --label … --milestone … --project "{{PROJECT_BOARD_TITLE}}"` (lands as Todo).
- **Status moves** (the agent doing the work makes them): **Todo** → **In progress** (work starts;
  also `gh issue edit <n> --add-assignee @me`) → **In review** (PR opened with `Closes #<n> (<code>)`) →
  **Done** (the board's built-in workflows do this when the PR merges or the issue closes; check
  they did — GitHub doesn't always close a linked issue, so close it by hand with a comment if not).
  `board.py move` stays the way to set a status, and is safe to repeat.
- **Progress notes** go on the issue as a short comment when a status changes or a plan
  deviates — what changed and why, never personal data or secrets.
- **Follow-ups, never TODOs.** A bug, gap or deferred review finding becomes a new issue
  (`Found in PR #<pr>`), not a code comment.
- **Decisions** the user must make become `type:decision` issues; the answer is recorded on the
  issue and in the spec, then the issue is closed.
- Agents may create, label, comment on, assign and move issues. They **never** delete issues,
  labels, milestones or the board, never close an issue that isn't done, and never edit a human's
  comment.
<!-- MODULE github-tracking: END -->

<!-- MODULE versioning: BEGIN -->
### 6.2 Versioning and merging

{{VERSIONED_PROJECTS}} {{VERSIONING_VERB}} with **release-please** (`release-please-config.json`,
`.release-please-manifest.json`, `.github/workflows/release-please.yml`). It reads commits **by
path**: a commit touching one project's directory counts only toward that project's next version.
On `main` it keeps one release PR per project open, which bumps the version, writes that project's
`CHANGELOG.md`, and on merge tags `<component>-vX.Y.Z`. First releases start at 0.1.0
(`initial-version`; some release types otherwise start at 1.0.0).

- **Commit messages follow Conventional Commits** (enforced by the commit-msg hook):
  `feat(<project>): …`, `fix(<project>): …`, `chore: …`, `docs: …`; `!` or a `BREAKING CHANGE:`
  footer for a breaking change.
- **A commit touches one project.** A change needing two (an API change and its client) is two
  commits, normally two PRs, the provider first and compatible with clients in the field.
- **Never hand-edit versions or CHANGELOGs**; release-please owns them. Merging a release PR is a
  human decision, like any merge.
- **Merge method: {{MERGE_METHOD}} only** (set in the repo's settings). **Never a merge commit**:
  release-please reads a merge commit as its PR's title, so every change in it lands in the
  CHANGELOG twice. With rebase-merge every commit lands on `main` as written, so each must stand
  alone: Conventional, one project, green. With squash-merge the PR title is the commit, so it is
  Conventional.
- **Stacked PRs.** A PR whose base is another PR's branch says so in its body. GitHub retargets it
  to `main` only when its base branch is deleted; otherwise it merges into the stale base branch,
  never reaches `main`, and `Closes #<n>` never fires. After a base PR merges, retarget its stacked
  PRs on purpose (`gh pr edit <n> --base main`); never merge a PR whose base branch already merged.
- **Deleting a merged branch:** only when no open PR targets it (deleting a base branch retargets
  its stacked PRs). If `git push --delete` trips the pre-push hook (pre-commit crashes on branch
  deletion in SHA-256 repos), use `gh api -X DELETE repos/<owner>/<repo>/git/refs/heads/<branch>`.
<!-- MODULE versioning: END -->

<!-- MODULE design-ui: BEGIN -->
### 6.3 Design system, theme and design before building any UI

No UI is designed or built without the design system, and no screen is planned or built from
imagination.

**The design system is the only source of the look.** The **design system** ({{DESIGN_SYSTEM_URL}})
defines every colour (per theme), type style, spacing step, radius and size as tokens, plus the
components, the voice, icons and motion.
- Something the UI needs that it lacks (a token, a component, a state of a component) is **added to
  the design system first**, with Claude in the main session, and approved by the owner. It is never a
  one-off value in a design or in code.
- The repo keeps a copy in `docs/design/system/` (`tokens.json` and its rules, with the version copied),
  because subagents can't open artifacts. The copy is never edited by hand: `/design` refreshes it after
  an approved change to the design system.

**The app implements it once, as its theme.**
- `{{THEME_PATH}}` maps the tokens into the app's theme, for every theme the design system defines
  (light and dark), with its fonts bundled. A test checks the theme against
  `docs/design/system/tokens.json`, so the two can't drift.
- `{{UI_COMPONENTS_PATH}}` implements the design system's components as the app's widgets/components.
- Screens use **only** theme tokens and those components. No colour, font, font size, weight, spacing,
  radius or duration is written as a literal in `{{FEATURE_UI_PATH}}`; one that is missing goes into the
  design system and the theme first.
- The theme and the components are the **first UI work**: no screen is built before them.

**Every screen is drawn first.** Before any work that adds or changes a screen, everything it shows
must be drawn on the **design canvas** ({{DESIGN_CANVAS_URL}}), with the design system installed in
it, and approved by the owner.
- **What must be drawn:** every screen the work touches, at {{SCREEN_SIZES}}, in every theme, and each
  state it can be in: empty, loading, error, offline, and permission asked or refused where they apply.
  Also every sheet, dialog, picker or notification it opens, the wording on it, and what changes with
  large text. A detail the code needs but the canvas doesn't show (a label, an error message, a
  disabled button) counts as missing.
- **Who draws it:** Claude, in the **main session**, through `/design <feature or issue>`. Subagents
  can't open artifacts. Existing artboards are kept and extended, never redrawn unasked.
- **Tracked:** design work is a `type:design` issue in the feature's milestone, and the feature's
  issues depend on it. It is closed when the **owner approves** the drawings.
- **Recorded in the repo:** `docs/design/README.md` lists every artboard (link, states, approval), and
  the feature's `docs/features/<feature>.md` gets a *Design* section with the artboard links and what a
  developer needs without opening the canvas: copy, states, tokens, spacing and interactions.
  Subagents build and review from that section.
- **Gate:** the architect does not plan UI steps until the design is approved; it stops and says
  `/design` is needed. A design change found while building goes back through `/design`, never
  improvised in code.
<!-- MODULE design-ui: END -->

### Issue codes (hard rule)

- **Every issue has a code**, `{{CODE_PREFIX}}-<slice letter><step>`, given when it is created and leading
  its title: `{{CODE_PREFIX}}-A2: …`. This covers features, bugs, chores, design and decision issues.
  No code is used twice.
- **A slice is a feature**, lettered in build order (`docs/slices.md` says what each letter means). A
  **step** is one PR-sized unit in it. A trailing letter splits a step (`{{CODE_PREFIX}}-A5a`),
  `{{CODE_PREFIX}}-<letter>-final` is the PR that merges the slice's base branch, and a parent issue
  takes the letter alone (`{{CODE_PREFIX}}-C: …`).
- **Work tied to no slice goes in the maintenance slice, `{{CODE_PREFIX}}-M`.**
- **A new code is the next free one:** check all issue titles (open and closed), the plans,
  `docs/slices.md` and the branches before taking it.
- **Never write a bare issue number.** Replies, reports, agent briefs, plans, docs, review findings,
  issue and PR text and commit bodies say `{{CODE_PREFIX}}-A2 (#45)`, and closing lines say
  `Closes #45 ({{CODE_PREFIX}}-A2)`. Commands still take the number alone. A PR number is written
  `PR #45`, so it is not mistaken for an issue.
- **Branch names carry the code in lowercase.** Existing branches, old plans and merged PRs are not
  rewritten.

### Commit & PR sizing (hard rule)

Small, incremental units are **non-negotiable** — they make review careful instead of
overwhelmed, let a reviewer build understanding gradually, and keep history bisectable and
revertable. This binds both the developer (commits) and whoever opens the PR.

- **Commits are small and atomic.** Each commit is **one logical, self-contained change** — a
  single concern (one behaviour, one fix, one refactor, one rename), of a size a reviewer can
  hold in their head. It leaves the working tree green (compiles, suite passes) and is
  **independently revertable**. Never bundle unrelated changes into one commit — split them.
  Imperative subject line; the body says **why**. Prefer a sequence of small commits over one
  sprawling one.
- **PRs are small, single-purpose, and incremental.** A PR does **one thing** and stays small
  enough to review in a single sitting — never hand a reviewer an overwhelming diff. Decompose
  large work into a **sequence of small, incremental PRs**, each landing a coherent slice and
  building on the last, so reviewers accumulate context gradually. If a branch is outgrowing a
  single reviewable PR, **stop and split it**. Unrelated changes (a config tweak, a drive-by
  cleanup) get their own PR rather than riding a feature branch.
- **Branching for larger features.** A small change is one short branch off the default branch
  → one PR to it. A **larger feature** uses a **base feature branch** off the default branch as
  its integration point: cut **short development branches off that base branch**, and open each
  slice's small PR **into the base feature branch** (not the default branch) — that is where the
  gradual, slice-by-slice review happens. When the feature is complete and green on the base
  branch, raise **one PR from the base feature branch → the default branch**. Topology:
  `main` ← `feat/<code>-<slug>` (the slice's base) ← `feat/<step code>-<slug>` (short dev branches), codes in
  lowercase. Each PR
  still needs its ≥1 approving human review; agents never merge.
- **Rule of thumb (not a hard line count):** if you cannot summarise a commit in one line or a
  PR in a few, it is doing too much — split it. Keep each unit independently reviewable and,
  ideally, independently revertable.

## 7. Definition of Done

A unit of work is done only when **all** of these hold:

- [ ] A plan exists in `docs/plans/` (for anything beyond a trivial fix).
<!-- MODULE github-tracking: BEGIN -->
- [ ] The work has a GitHub issue with area/type/priority labels and a milestone; its board
      status is current, and the PR says `Closes #<issue> (<code>)`.
<!-- MODULE github-tracking: END -->
<!-- MODULE design-ui: BEGIN -->
- [ ] UI work: every screen and state it builds is drawn on the design canvas and approved (§6.3),
      recorded in the feature doc's *Design* section, and the build matches it.
- [ ] UI work: built only from the theme and the shared UI components; no literal colour, font, size,
      spacing, radius or duration in feature code; any new token or component went into the design
      system first.
<!-- MODULE design-ui: END -->
- [ ] Tests were written first and now pass; acceptance criteria are covered.
- [ ] The full test suite is green; linters/type-checks pass.
- [ ] Public code has docstrings; non-obvious logic has comments.
- [ ] Every touched module has an up-to-date `README.md`; each feature has its
      `docs/features/` product doc; architecture / code-structure docs updated.
- [ ] Learnings appended to `docs/learnings/README.md`.
- [ ] No security issue introduced (Rule C): secrets safe, inputs validated, no injection,
      parameterised queries, no vulnerable deps.
<!-- SETUP: domain-safety — keep this checkbox only if you kept rule §3.8; else delete it. -->
- [ ] Domain safety invariants (§3.8) intact and not bypassable.
- [ ] New external dependency (if any) sits behind an abstract interface — and no gratuitous
      abstraction was added elsewhere (the abstraction bar holds).
- [ ] Commits are small and atomic, and the PR is small, single-purpose, and incrementally
      reviewable (§6 → *Commit & PR sizing*) — oversized work was split, not shipped whole.
- [ ] Issues, steps and branches carry their codes, and no issue number is written bare (§6).
- [ ] The `code-reviewer` report was produced and its blockers/required actions resolved.
- [ ] The PR follows `.github/pull_request_template.md` with every checklist item complete.
<!-- MODULE versioning: BEGIN -->
- [ ] Commits are Conventional and each touches one project; no hand-edited version or CHANGELOG.
<!-- MODULE versioning: END -->

## 8. Model policy and usage budget

**Opus-tier judgement where it matters, Sonnet-tier for the rest.** The premium model plans and
reviews high-risk work, where its judgement is the point and its context stays small. Sonnet runs the
long sessions: it orchestrates every PR and builds under strict TDD. A long orchestrating session on the
premium model costs far more of a usage limit for work that is mostly briefing and bookkeeping
(measured on the origin project: four premium-orchestrated PRs used 164M premium tokens), so the strong
plan and the T3 review **bracket** the cheaper sessions. That bracket, plus strict TDD, is the guard
against hallucination and rework.

- **architect** — `model: opus`, `effort: xhigh` (pinned in frontmatter), so plans are thorough
  whatever model the session runs on.
- **code-reviewer** — `model: inherit`, `effort: xhigh`. For T3 the orchestrator spawns it fresh with
  `model: opus`; for lower tiers it runs on the session's Sonnet, or the orchestrator reviews.
- **senior-full-stack-dev** — `model: sonnet` at `effort: xhigh`, both pinned in its frontmatter
  (the `effort` field overrides session effort per
  [Claude Code sub-agents docs](https://code.claude.com/docs/en/sub-agents)). It executes a detailed,
  TDD-ordered plan (faithful execution, not open design), so a strong Sonnet is enough even for T3,
  with escalation to the premium model when it misses the same item twice.
- **Per-PR tier** — the frontmatter above is the default; the spawner overrides `model`/`effort`
  per run from the PR's tier (below).
- A user's explicit model choice on any invocation **always wins**.

**Tiers: the review follows the risk.** The architect gives every PR a tier in the plan's PR table;
whoever orchestrates the PR applies it.

| Tier | Signals | Developer | Review | Orchestrating session |
|---|---|---|---|---|
| **T0** mechanical | docs only, generated files, renames, branch merges | none: the orchestrator does it | orchestrator, briefly | Sonnet-tier |
| **T1** routine | follows an existing pattern closely | `senior-full-stack-dev`, `sonnet`, `medium` | orchestrator | Sonnet-tier |
| **T2** standard | new shared component, untrusted input, accessibility-heavy, tricky tests | `senior-full-stack-dev`, `sonnet`, `xhigh` | orchestrator, with the reviewer's recurring-findings list | Sonnet-tier |
| **T3** high-risk | {{HIGH_RISK_AREAS}} | `senior-full-stack-dev`, `sonnet`, `xhigh` | a fresh `code-reviewer`, `opus`, `xhigh` | Sonnet-tier |

The **architect** always runs at its pinned premium setting.

**Adjusting a tier:**
- **Bump up by paths:** a diff that touches {{RISKY_PATHS}} moves up a tier, whatever the plan says.
- **Escalate on failure:** if a Sonnet developer misses the same review item twice, or stalls, the rest of that step runs on `opus`.
- **Step down:** a T2 step that turns out to be plain wiring may drop to `medium`.
- Say so whenever you adjust a tier.
- Start orchestrating sessions on the Sonnet tier. The next PR's tier is still announced at the end of the previous session, so the user knows which review it gets.

**Usage budget (every session and agent).** Measured on the origin project: every tool call re-sends the agent's whole context, so usage is the context size times the number of calls. Most of it was large contexts re-sent hundreds of times (developers reaching 350–560k), and waiting for slow suites by polling.
- **Read narrowly.** Read the digest index `docs/learnings/DIGEST.md` and the parts the work touches, not the full learnings log. Read large plans and READMEs by section (`grep -n`, then offset/limit). `tools/agent/guard.py`, a PreToolUse hook, refuses whole reads over 48 KB (by Read or `cat`).
- **Brief by section.** A brief cites the plan step and decisions by section, not whole files; the agent files already carry the standing rules, so a brief never repeats them.
- **Keep agent contexts small.** A PR is built by fresh developers in phases (one per layer; a UI step is state, screen, then snapshots; then docs), a fix round goes to a fresh agent once the builder is large, and a fresh agent ships the PR (`/orchestrate-pr`). The orchestrator keeps only what needs judgement.
- **Get the first hand-back clean.** The developer runs the self-review list in its agent file before reporting. The list is built from past review findings; add to it whenever a review finding repeats.
- **Scale mutation evidence to risk** (`senior-full-stack-dev.md`).
- **Tests only through `tools/agent/runner.py`, and never wait by polling.** One call runs a test command detached, waits, and prints a short summary; `runner.py mutate` does a mutation in one call; `runner.py check` runs the full suite and stamps the tree so the pre-push hook doesn't repeat it. The guard refuses the slow commands in `guard.json` when run directly, and `sleep` waits.
- **One session per PR.** Open the PR, report, and end the session, so no context is carried between PRs. `/orchestrate-pr` runs this loop.
<!-- MODULE github-tracking: BEGIN -->
- **Query the board, don't read it whole.** `board.py list` with filters, `gh issue view <n>` for one issue.
<!-- MODULE github-tracking: END -->
- **Delegate bulk reading.** When one-off bulk reading is needed (a long log or file), hand it to a Sonnet-tier agent and keep the orchestrating session's context small.
- **Measure, don't guess.** `python3 -I tools/agent/usage_report.py` prints per-PR token use from the local Claude Code transcripts (`--pr <id>` for one row). Each PR session ends with its row; check the table before changing this policy.

Rationale in one line: **the premium model plans and reviews the risky work → Sonnet orchestrates and
builds → every agent reads only what it needs and waits without polling.**

<!-- MODULE graphify: BEGIN -->
## graphify

This project has a knowledge graph at graphify-out/ with god nodes, community structure, and cross-file
relationships. It is **one graph at the repo root**, built **code-only** (local tree-sitter AST, no
model tokens, nothing leaves the machine) unless the owner chose to include the docs.
`.graphifyignore` keeps generated code out. graphify is pinned at `graphifyy=={{GRAPHIFY_VERSION}}`
(`uv tool install`); re-vet its PreToolUse hook (`graphify hook-guard`, hint-only) on any upgrade. Its
git hooks rebuild the code graph on commit, checkout, merge and rebase.

**Installing graphify is the user's job, never an agent's.** A SessionStart hook
(`tools/agent/graphify_check.py`) checks that graphify is installed at the pinned version with its git
hooks. If anything is missing it tells the session, and you must **ask the user** in your first reply
to run the exact command it names. Do not install, upgrade or hook it yourself. Until it's fixed, grep
and read files as usual; the graph hint hooks stay silent.

Rules:
- When graphify-out/graph.json exists, run `graphify query "<question>"` before your first grep, search
  or source-file read for a codebase question, and put this rule in every subagent prompt that explores
  code. Read raw files only for lines the graph or an earlier read already located. Use
  `graphify path "<A>" "<B>"` for relationships and `graphify explain "<concept>"` for focused
  concepts. These return a scoped subgraph, usually much smaller than GRAPH_REPORT.md or raw grep output.
- Read graphify-out/GRAPH_REPORT.md only for broad architecture review or when query/path/explain do
  not surface enough context.
- After modifying code, run `graphify update .` to keep the graph current (AST-only, no API cost). The
  post-commit hook does this after every commit, so the refreshed graph is always one commit behind: a
  PR that changes code ends with its own commit `chore: refresh the code graph` (only
  `graphify-out/graph.json` and `GRAPH_REPORT.md`).
- A run of docs-only commits can set `GRAPHIFY_SKIP_HOOK=1`: a background rebuild racing pre-commit's
  stash can fail a commit and let the next one sweep up its staged files.
- Clusters stay unnamed (`Community N`) unless the owner asks: naming them calls a model, so never run
  `graphify label` or `cluster-only` without `--no-label`. Docs go into the graph (`/graphify . --update`,
  model tokens) only when the owner asks.
- A committed graphify-out/graph.json is rewritten whole on every build, so a large diff to it in a pull
  request is expected. Do not flag it as churn or suggest skipping the graph rebuild or its hooks.
- If a pull or checkout is blocked by untracked `graphify-out/` files (the post-checkout hook rebuilt
  on a branch without them), delete those generated files and pull again; check `git log -1` before
  branching.
<!-- MODULE graphify: END -->

## 9. Conventions

- Absolute imports within a module; modules communicate through defined interfaces, not by
  reaching into each other's internals.
- Config via environment + typed settings; secrets never committed.
- Migrations for every schema change (no manual DB edits).
- Small, atomic, single-purpose commits and small, incremental PRs — see the hard rule in
  §6 → *Commit & PR sizing*; the working tree stays green.
- **Local quality gates via pre-commit** (`.pre-commit-config.yaml`): secret scanning +
  `{{LINT_FORMAT_TOOL}}` on **commit**; the full `{{TEST_FRAMEWORK}}` suite on **push**. Install
  once with `pre-commit install && pre-commit install --hook-type pre-push`. Do not skip with
  `--no-verify`. These gates complement, but do not replace, TDD and the `code-reviewer`.
