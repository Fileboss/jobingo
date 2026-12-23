---
date: 2026-12-03
status: superseded
applies_when: Working on the reference letter, what draft_letter reads besides the CV and the offer, or where the model's inputs about the user are entered.
---

# A reference letter of the user's, on « Mon CV », for the tone and form only

Superseded by [2026-12-23-letters-are-built-from-blocks.md](2026-12-23-letters-are-built-from-blocks.md).

## Question

The user wants to give a cover letter they already wrote, so that new letters take its tone and form. Where does it go (there is no « Profil » screen), and what may the model take from it?

## Decision

- It is entered in a « Lettre de référence » card on the « Mon CV » screen, with its own save button. The Identité screen keeps its promise that nothing on it goes to the model.
- It is stored apart (`letter_examples`, one per account) and read by `draft_letter` from prompt v5 on, inside `<lettre_de_reference>`, for its tone, register and form.
- It is never a source: a figure or name taken from it is refused like any other, and code refuses a slot that copies eight words in a row from it.
- A text with an e-mail, a phone number or a link is refused at save. The identity's values are redacted from it before each call, like every other field.

## Why

The user chose the « Mon CV » screen, the other text about them that the model reads. The rest follows the project's key features: the model invents no fact, and personal data does not go to it.
