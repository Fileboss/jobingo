---
date: 2026-12-07
status: active
applies_when: When writing or extending the README, or adding a feature, a screenshot or a figure to what presents the project.
---

# The README presents the app quickly; the details live in `docs/features.md`

## Question

The README had grown to explain every screen, the eval table, the engineering foundations and the Claude Code setup. Should it keep explaining everything, or only present the app?

## Decision

The README presents the app in a minute: what it is, one screenshot, what it does and why it can be trusted in a few bullets, the stack on one line, and how to run it. Everything detailed (each screen, the eval results, the engineering foundations, the guardrails, the roadmap, the repository layout) goes in `docs/features.md`, linked from the README. A new feature gets its explanation there, and at most a bullet in the README.

## Why

The user wants the README to present the app quickly, not to explain everything.
