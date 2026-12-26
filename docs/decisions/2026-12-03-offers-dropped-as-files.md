---
date: 2026-12-03
status: active
applies_when: Working on how offers enter the app, the Offres screen's paste field, or which file formats the app reads.
---

# Offers can be dropped as files: txt, md, doc, docx, odt and pdf

## Question

A tester asked to drag and drop offers as files. Which formats to accept.

## Decision

Accept plain text, Markdown, Word (`.doc` and `.docx`), LibreOffice Writer (`.odt`) and PDF, dropped anywhere on the Offres screen or chosen with a button. The server reads the text with code, from the file's bytes rather than its name, and puts it in the paste field after what is there. The user reads it, then extracts as for a pasted text: no model call happens on the drop.

`.doc` goes through `antiword`, a system program installed in the image. Without it, the app asks for another format. Since it is not tried on a real file, the screen marks `.doc` as « expérimental », in the list of formats and in a refusal.

## Why

The user's choice of formats. Filling the field rather than extracting at once is Claude's: it keeps the step where the user sees what the model will read.
