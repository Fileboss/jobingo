---
date: 2026-12-09
status: active
applies_when: Creating a branch or worktree for new work while a `release/**` branch holds work not yet merged into `main`.
---

# Start new work from the release branch in progress, not from `main`

## What happened

An audit of the client was started on a branch made from `origin/main`. The most recent code was on `release/accounts-login`, the branch of the hosted release, still unmerged because its work (notably the security part) is in progress. The audit's files, such as `OfferForm.svelte`, `TagInput.svelte` and the login page, did not exist on `main`.

## What to do instead

Base new work on the release branch in progress, so that it merges cleanly when that branch is merged step by step. Never push to the `release/**` branch itself: it triggers the image release workflow. Push only the new branch.

Since 0.4.0, releases are made from `main` (`docs/decisions/2026-12-23-release-from-main.md`): once `release/accounts-login` is merged, `main` is the base again.

## Prevention

Instruction only.
