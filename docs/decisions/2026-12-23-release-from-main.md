---
date: 2026-12-23
status: active
applies_when: Publishing the hosted release's image, choosing the branch new work starts from or merges into, or tagging a version.
---

# Releases are made from main

## Question

Where the 0.4.0 work merges, and which branch the hosted release's image is built from. Until 0.3.1 both were `release/accounts-login`, never merged into `main`.

## Decision

Everything goes to `main`, and 0.4.0 is released from it. A version has its own branch and pull request: the user tries it locally, then merges it into `main`, and the merge creates the release. New work starts from `main` and merges into it.

How it is applied (Claude's choices, open to change): the workflow releases when the version in `pyproject.toml` has no tag yet: it publishes the image, then creates the `v*` tag and the GitHub release. A merge that keeps the version publishes nothing, and nobody pushes a tag by hand. Branches merge into `main` with a merge commit, not a squash, so that the tags already published stay in its history.

This replaces `2026-11-22-release-image-from-a-release-branch.md`. The versions and changelog entries of `2026-12-03-versioned-releases-with-a-changelog.md` stay, with the tag created by the workflow.

## Why

Not stated.
