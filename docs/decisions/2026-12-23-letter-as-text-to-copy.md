---
date: 2026-12-23
status: active
applies_when: Working on the letter workshop's screen, on what a letter can be exported as, or on how a letter reaches an e-mail.
---

# The workshop shows the whole letter as text, to copy into an e-mail

## Question

How a finished letter leaves the app when no formal PDF is needed.

## Decision

Between the workshop and the PDF preview, the whole letter shows as plain text, to copy and paste into an e-mail. The text comes first, then the PDF's download and preview.

How it is applied (Claude's choices, open to change): the text is always shown, under the letter, or beside it on a wide screen, where « Aperçu du PDF » takes its place on request, so the PDF stays closed by default (`2026-12-23-letter-workshop-layout.md`). It runs from « Madame, Monsieur, » to the signature, without the page's contact details, date and recipient. The subject is copied apart, since it goes in another field. The server writes it with the same words as the PDF.

## Why

The user often copies and pastes a letter, and needs a real e-mail more often than a formal document.
