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

Playwright test `a monthly salary is entered as the offer states it` in `apps/web/src/routes/offres/offres.e2e.ts`, `test_a_monthly_salary_is_stored_as_stated_and_rated_over_a_year` in `tests/test_offer_edits.py`, and cases `ext-07`, `ext-24` and `ext-25` of the `extract_offer` eval.
