<!-- MODULE design-ui (SETUP.md Step 1.6): delete docs/design/ if the module is declined. -->
# Design index

Every screen is drawn on the design canvas, from the design system, and approved before it is planned
or built (CLAUDE.md §6.3). This file is the repo's index of the canvas, so agents that can't open it
know what exists. `/design` keeps it current.

- **Design canvas:** {{DESIGN_CANVAS_URL}}
- **Design system:** {{DESIGN_SYSTEM_URL}}
- **Look and feel:** {{LOOK_AND_FEEL}}

## Design system and theme

No UI is designed or built without the design system, and the app builds its UI only from the theme
that implements it (CLAUDE.md §6.3).

| | Where | State |
|---|---|---|
| Design system | {{DESIGN_SYSTEM_URL}} | <!-- its tokens (colour themes, type, spacing, radii, sizes) and components --> |
| Copy in the repo | [`system/tokens.json`](system/tokens.json), [`system/README.md`](system/README.md) | Version <!-- id -->, copied <!-- date -->. Refreshed only by `/design`, after an approved change. |
| App theme | `{{THEME_PATH}}` | **Not built yet.** The first UI work, before any screen. |
| App components | `{{UI_COMPONENTS_PATH}}` | **Not built yet.** Built with the theme. |
| Canvas | Installs the design system | <!-- installed / not yet --> |

## Artboards on the canvas

Status: **Approved** (owner approved this screen and its states) · **Drawn** (on the canvas, not yet
approved) · **Missing**.

| Artboard | Screen | Themes | States drawn | Status | Issue |
|---|---|---|---|---|---|
| <!-- [Name]({{DESIGN_CANVAS_URL}}#artboard-Name) --> | | | | | |

## Screens the spec needs that have no artboard yet

<!-- Drawn through `/design` when their work comes up. Cite the spec's requirement IDs. -->
