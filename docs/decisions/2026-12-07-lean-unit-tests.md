---
date: 2026-12-07
status: active
applies_when: When adding tests, or tempted to add a small unit test next to one that already checks the same behaviour.
---

# Keep the tests as few as possible, without losing what they check

## Question

The suite had many small unit tests, some checking a behaviour another test already checked (the same parser rule in three files, one render per assertion, a test per error message). Should it keep growing that way?

## Decision

Reduce the tests to the minimum that keeps the same checks: one test per behaviour, with its cases in a parametrized table rather than a test each; assertions on the same set-up or the same render in one test; no test that only repeats what an integration test or the isolation test (`tests/test_isolation.py`) already asks. Guardrail tests (architecture, isolation, contract, records, personal data, deployment promises) and regression tests stay. A reduction is checked with per-test coverage: no line or branch of the code may lose its coverage.

## Why

The user asked to reduce the unit tests as far as possible without losing quality, or only minimally.
