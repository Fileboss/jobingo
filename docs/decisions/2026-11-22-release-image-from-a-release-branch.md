---
date: 2026-11-22
status: superseded
applies_when: publishing the hosted release's image, changing which branch it is built from, or merging the release work into main
---

# The release image is built on GitHub from a release branch, not from main

Superseded by [releases are made from main](2026-12-23-release-from-main.md).

## Question

Where the hosted release's Docker image comes from, and whether the release work merges into main first.

## Decision

The release work stays on its own branch (`release/accounts-login`), pushed but not merged into main. A GitHub Actions workflow (`.github/workflows/release-image.yml`) builds the image from any `release/**` branch, runs `make smoke` on it, then publishes it to GitHub's container registry (`ghcr.io/<owner>/jobingo`), tagged with the branch name and the commit. The package is public, like the repository: the server pulls it without logging in.

## Why

Not stated.
