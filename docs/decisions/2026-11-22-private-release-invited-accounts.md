---
date: 2026-11-22
status: active
applies_when: working on accounts, authentication, sign-up, password handling or hosting
---

# A private hosted release, with accounts created from the command line

## Question

Whether the app stays a local, single-account demo, or is hosted for a few people the user invites, and how those people get an account.

## Decision

The app is hosted on a server of the user's, for the user and two invited people who are not developers. They use it for a real job search.

- Several accounts, each with its own data, behind a real login (password, session cookie).
- Accounts are created by the user from the command line. No sign-up page, no way to create an account in the app.
- No "forgot password": the user resets a password from the command line.
- The portfolio goal stays: this release is also what the demo shows.

The plan is in `docs/release.md`.

## Why

The user wants to know whether the app holds up in a real search, used by people close to them.
