---
date: 2026-12-03
status: active
applies_when: Deciding who sees « Suivi de l'IA », adding a screen or route meant for the server's administrator, or configuring the hosted release's accounts.
---

# « Suivi de l'IA » can be reserved to named accounts

## Question

Whether every invited account sees the observability page, on a server whose model costs are shared by all accounts.

## Decision

`OBSERVABILITY_USERS` lists, by username and comma separated, the accounts that see « Suivi de l'IA ». The others do not get the navigation link, the screen says it is not open to them, and every `/api/observability` route refuses them with a 403. `/api/me` says whether the account sees it.

Confirmed by the user: once the setting exists, an account it does not name sees nothing of the page, neither its own calls nor anyone's.

The named accounts see every account's usage, calls (prompts and answers included) and log, each row with its account's name, and the usage has a « Par compte » table. This is the one place where a query reads several accounts' rows, on purpose.

Claude's choices, not the user's: left unset, every account sees « Suivi de l'IA » but only its own calls, as in development and the demo; set but empty, none does. The hosted release's example (`deploy/.env.example`) sets it.

Consequence to tell invited users at onboarding: the administrator can read the prompts their calls sent, which hold their CV's content and the offers, but not their identity, which is redacted before the call.

## Why

Not stated.
