---
date: 2026-12-03
status: active
applies_when: Preparing a release, publishing the hosted release's image, or naming what a release holds.
---

# Each release is a version tag with a changelog entry

## Question

How a push of the hosted release is named and described, beyond the branch and the commit.

## Decision

A release is a `vX.Y.Z` tag on `main` (on the release branch until 0.3.1), with an entry in `CHANGELOG.md` (English, grouped as Added, Changed, Fixed, and Upgrading when migrations or the image change). Since 0.4.0, merging the version into `main` creates the tag (`2026-12-23-release-from-main.md`); before, pushing the tag did the rest. It publishes the image as `X.Y.Z` too, besides `sha-<commit>`. The workspace's `pyproject.toml` versions follow it. Claude prepares the version; the user pushes and merges, and Claude summarizes the changelog in French in the conversation.

0.1.0 is the first release (2026-11-22, untagged); 0.2.0 is the first tag.

## Why

Not stated.
