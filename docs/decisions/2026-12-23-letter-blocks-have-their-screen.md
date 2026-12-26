---
date: 2026-12-23
status: active
applies_when: Changing the main navigation, or working on where letter blocks are managed or where a letter is started.
---

# Letter blocks have their own screen in the menu, and a letter is composed from an offer

## Question

Letter blocks were managed at the bottom of « Mon CV », and the workshop opened only from an application's page. The user looked for them and did not find them.

## Decision

- « Blocs de lettre » (`/blocs`) is an entry of the main navigation. The user adds, edits, orders and deletes blocks there, and nowhere on « Mon CV ».
- A letter is composed from those blocks on the offer's page. Where a letter is started or composed, a link leads to the blocks' screen.

How it is applied (Claude's choices, open to change): the entry comes right after « Mon CV », since both hold what the user prepares once. A letter still belongs to an application, so composing from an offer creates its application when there is none, and the page says so. The application's page keeps its own button.

The rest of `2026-11-10-navigation-and-exchanges-screen.md` stays.

## Why

Managing the blocks inside the CV's screen felt odd to the user.
