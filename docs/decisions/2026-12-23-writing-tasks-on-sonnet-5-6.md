---
date: 2026-12-23
status: active
applies_when: Choosing or changing the model of the writing tasks, its thinking or effort, or reading eval scores made with Sonnet 5.5.
---

# The writing tasks run on Sonnet 5.6

## Question

Which model runs the tasks that ran on Sonnet 5.5: `select_cv_content`, `draft_letter`, `adapt_letter`, `draft_reply` and the reply part of `injection`.

## Decision

Sonnet 5.6 everywhere Sonnet 5.5 was. Haiku 5.5 stays on the fast tasks. The user runs every eval suite on it.

Sonnet 5.6 cannot turn thinking off, as these tasks did. They run with adaptive thinking at effort low, chosen by the user after a first run at medium, and with more room in `max_tokens`, since thinking counts in it.

Measured on 2026-12-23 at effort medium, Sonnet 5.6 against Sonnet 5.5 the same day, but for `select_cv_content` whose 5.5 figure is from 2026-11-12: `select_cv_content` 14/14 against 13/14, `draft_letter` 8/8 against 7/8, `draft_reply` 6/6 on both, `adapt_letter` 7/8 on both, `injection` 14/15 on both. The four writing suites cost 0.387 $ against 0.277 $.

Measured again the same day at effort low: the same score on every suite, for 0.332 $.

## Why

Effort low is for the cost: at medium, the writing suites cost about 40 % more than on Sonnet 5.5. The reason for the model itself is not stated.
