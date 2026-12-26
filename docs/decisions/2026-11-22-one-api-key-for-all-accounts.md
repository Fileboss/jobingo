---
date: 2026-11-22
status: active
applies_when: configuring the Anthropic key, the cost caps, or what each account may spend on the model
---

# One Anthropic key for all accounts, paid by the user

## Question

Whether each account brings its own Anthropic key and has its own caps, or all accounts share one.

## Decision

One key, set on the server, pays for every account. The daily and monthly caps are global: they cover the spending of all accounts together.

## Why

The app spends little, and the user offers it to the people they invite.
