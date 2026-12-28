# <Project name>: product requirements

| Field   | Value |
|---------|-------|
| Status  | Draft \| Approved |
| Owner   | <who decides> |
| Updated | YYYY-MM-DD |

<!-- Written with `/prd`. Keep it as short as the product allows: one or two pages for a small tool. Delete
a section that doesn't apply. Agents read it by section, so keep these headings and their numbers. Say what
the product must do, not how to build it. Never guess: anything undecided goes in section 10. -->

## 1. Summary
*What it is, who it's for and why it's worth building, in 2–4 sentences.*

## 2. Users and goals
*Each kind of user and what they need to get done. How we'll know it works: a few results to check.*

## 3. Scope
- **In the first release:** <what it must do to be useful>
- **Not now:** <wanted, but later>
- **Never:** <what this product is not>

## 4. Requirements
*One block per feature. IDs are permanent: never reuse or renumber one; mark a dropped one "Dropped".
Each criterion is one result a test can check, including what happens when things go wrong.*

### R1: <feature> (release 1)
*What the user can do, and why.*
- **AC1.1** When <situation>, <result the user can see>.
- **AC1.2** When <bad input or failure>, <what happens instead>.

## 5. User flows
*The main journeys, step by step. Include first use, empty, error and offline cases where they apply.*

## 6. Data and integrations
*What is stored, how long and where; what is personal or sensitive; outside services and what happens when
they are down; imports and exports.*

## 7. Limits and qualities
*Only what matters here, with numbers: speed, size, platforms, offline, accessibility, privacy, cost. Also
any technology that is already decided, and why.*

## 8. Rules that must never be broken
*Hard rules no setting may turn off (e.g. "never lose a saved bookmark"). "None" is a fine answer.*

## 9. Look and feel
*Only with a UI: platforms and screen sizes, light and dark, tone, products to resemble or avoid, and links
to any existing design.*

## 10. Release order and open questions
| Release | Requirements | Ready when |
|---|---|---|
| 1 | R1 | <what a user can do> |

| Open question | Options (recommended first) | Blocks |
|---|---|---|
| <question> | <options> | R1 |
