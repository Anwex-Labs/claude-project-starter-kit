---
description: Set this repo up from the starter kit - interview the user, copy and fill the files, wire the guardrails
---

Set up **this** repo from the Claude Project Starter Kit.

1. Find the kit's setup guide: `.starter-kit/SETUP.md` (the usual install), else `SETUP.md` at the repo
   root (the kit's files were copied straight in). If there is neither, say so and give the user the
   install commands from https://github.com/imagh/claude-project-starter-kit#quick-start. Don't
   set anything up from memory.
2. If this repo **is** the kit itself (its `origin` is `claude-project-starter-kit`), ask first: is this a clone
   to turn into a new project (go on, and have them point `origin` at their own repo), or the kit's own
   checkout (stop: setup would overwrite its templates)?
3. If this repo is **already set up** (its `CLAUDE.md` is the kit's constitution with the placeholders
   filled), don't run setup again: it would undo the user's changes. To get a newer kit, point them to `/update-kit`. For `add <module>`, follow the
   guide's *Adding a module later*. If the product changed, point them to `/prd`.
4. Read the guide from top to bottom, in parts if it is long, then follow it step by step. It is an
   interview that settles the PRD first (then one round of questions in quick setup), each question with a
   recommended default. Never overwrite a file they already have without showing the diff and getting
   their OK.
5. Finish with its Step 5 checks and Step 6, and show the user the full diff before committing.

"quick" below means the guide's *Quick setup*. Anything else the user adds (a stack, a project name)
answers the matching questions; still confirm what you inferred.

$ARGUMENTS
