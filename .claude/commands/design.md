---
description: Draw any missing screens, states or UI details on the design canvas before UI work is planned (CLAUDE.md §6.3)
---

<!-- MODULE design-ui (SETUP.md Step 1.6): delete this file if the module is declined. -->

You make sure every screen and UI detail a piece of work needs is drawn on the design canvas, from
the design system, and approved by the owner **before** it is planned or built (CLAUDE.md §6.3). You
run in the main session: only it can open and edit Claude artifacts, so never hand this to a
subagent.

- Design canvas: {{DESIGN_CANVAS_URL}}
- Design system: {{DESIGN_SYSTEM_URL}}
- Repo index: `docs/design/README.md`; the design system's copy: `docs/design/system/`

Arguments: the feature, spec requirement IDs or issue number. Ask if none is given.

## 1. Know what the work needs
- Read the issue (`gh issue view <n>`), the spec sections it cites (by section), and
  `docs/features/<feature>.md` if it exists.
- List what the work will show, as a table of **screen × state × light/dark** (or the themes the
  design system defines). States: default, empty, loading, error, offline, and permission asked or
  refused, where each applies. Add every sheet, dialog, picker and notification, and the copy, labels,
  errors and disabled controls the code will need.
- List the design-system **tokens and components** the work uses, and check each against the design
  system (its `project/README.md` and `project/tokens.json`).
  - Something missing, such as a new token, component or state of a component? **Add it to the design
    system first**, following that artifact's type instructions, with the same issue and approval as
    the screens.
  - After the owner approves a change to the design system, refresh the repo's copy: overwrite
    `docs/design/system/tokens.json` and `README.md` with the approved files, update the version line,
    and open an issue to update the app's theme to match.

## 2. Compare with the canvas
- Read the canvas: its type's instructions and `project/canvas.json` first, then only the artboards
  that may cover this work. People edit it by hand, so never trust a copy you read earlier.
- Mark each row of the table as **drawn**, **partly drawn** (say what's missing) or **missing**.
  Nothing missing? Say so with the artboard links, make sure `docs/design/README.md` and the feature
  doc's *Design* section are current, and stop.

## 3. Track it
- Find or create the `type:design` issue (the UI's area label, `type:design`, a priority, the
  feature's milestone). Body: the table from step 2 and what will be drawn. Move it to **In progress**.
- Show the user the gaps in a few lines and confirm before drawing anything large.

## 4. Draw it on the canvas
- Follow the canvas type's instructions for revising a canvas exactly. Install the design system in
  the canvas if it isn't installed yet. Draw **only** with its tokens and components, with no one-off
  colours, sizes or spacing, and follow its voice and the spec's look and feel ({{LOOK_AND_FEEL}}).
- Add new artboards next to the related ones, with clear titles ("Search · empty · dark"), at
  {{SCREEN_SIZES}}. Extend existing artboards only where asked or needed; never redraw an approved one
  unasked. Keep every hand edit you find.
- Real copy only: no lorem ipsum and no invented facts; made-up people and data only.

## 5. Record it in the repo
- `docs/design/README.md`: one row per artboard (link `…#artboard-<name>`, screen, states, themes,
  status **Drawn** → **Approved**, issue).
- `docs/features/<feature>.md` → *Design* section: the artboard links, plus everything a developer
  needs without the canvas: copy, states and when each shows, tokens, spacing, sizes and interactions.
- Commit these docs on a `docs/design-<feature>` branch and open a PR that refers to the design issue.

## 6. Get approval
- Move the design issue to **In review**, and give the user the artboard links and a short list of
  what was drawn and any open questions.
- Only the **owner** approves. When they do, set the rows to **Approved** in `docs/design/README.md`,
  close the design issue, and tell the user the work can now be planned (`/architect`). Their changes
  go back to step 4.

Name issues, steps and branches by their `{{CODE_PREFIX}}` code, and never write a bare issue number (CLAUDE.md §6, *Issue codes*).

$ARGUMENTS
