---
date: 2026-12-03
status: active
applies_when: Working on CV keywords (tags) in the form or the text format, or on a field that holds a list of terms the user types.
---

# Keywords are bubbles in the form, and quoted in the text when they have several words

## Question

A tester could not enter a keyword of several words, such as « Gestion de projet »: the form split keywords on spaces, and the text mode writes each one as a `#word`.

## Decision

In the form, keywords show as horizontal bubbles: a comma, or Enter, closes one, a bubble has a button to remove it, and Backspace in the empty field brings the last one back as text. In the text mode, a keyword of several words is written in quotes, `#"gestion de projet"`; a one-word keyword stays `#python`. Both modes store the same keyword.

The objectives' lists (places, excluded keywords, excluded companies) use the same bubbles.

## Why

The user wants the input to look like other apps' keyword fields. The objectives' lists follow for consistency, which is Claude's choice.
