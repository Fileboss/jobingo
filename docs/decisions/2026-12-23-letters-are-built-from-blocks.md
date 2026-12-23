---
date: 2026-12-23
status: active
applies_when: Working on cover letters, the blocks they are built from, what the model reads or writes in a letter, or where the user's own letter texts are entered.
---

# Letters are built from the user's own named blocks, then adapted to the offer

## Question

The app stored one reference letter, for the tone, and the model wrote the letter. A tester whose main document is the letter would rather reuse their own paragraphs.

## Decision

- The user stores any number of letter blocks, each with a name of their own, in place of the reference letter.
- A workshop builds a letter by picking from these blocks. The model can then adapt it to the offer.
- « Rédiger une lettre », where the model writes the passages, stays beside the workshop.
- Everything can be done by hand, with no model call: composing, editing and downloading.

## Why

For some users the letter matters more than the CV, and it is made of paragraphs they have already written.
