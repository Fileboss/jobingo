---
date: 2026-12-23
status: active
applies_when: Preparing a release, writing the changelog, or tempted to show release notes in the app.
---

# Release notes are GitHub releases, made from the changelog

## Question

The release notes were not clear enough. Should they be a screen in the app, or live with the code?

## Decision

On the Git side only: a clear changelog, and a real GitHub release for each version tag. No « Nouveautés » screen in the app. The next version is 0.4.0.

## Why

The user thinks the notes look unclear because no release was ever made properly, only tags.
