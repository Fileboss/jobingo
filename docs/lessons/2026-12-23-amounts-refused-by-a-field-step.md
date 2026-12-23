---
date: 2026-12-23
status: active
applies_when: Adding a number field, or storing, filtering or showing an amount that offers state in several ways.
---

# A number field accepts what offers really state, monthly salaries included

## What happened

A monthly salary could not be stored: the extraction left it out on purpose, and the correction form refused it, because `step="1000"` makes the browser block any amount that is not a round thousand.

## What to do instead

Use `step` only for a real constraint, not for the arrows' convenience. Store an amount as stated, with its period, and compute the yearly equivalent in code.

## Prevention

To come with the fix: ticket 5 of `docs/briefs/testers-feedback-0.4.md`.
