---
date: 2026-12-03
status: active
applies_when: Styling a form field, a list of bubbles or a card that holds text the user types, or checking a screen's layout.
---

# Long texts wrap inside their card, at every width

## What happened

A tester saw texts running out of their boxes in the CV form, with no more detail. On a fictional CV with long texts, four causes showed:

- A long unbroken word (a URL, a long keyword) set the minimum width of a self-sizing textarea, so the whole page grew wider than the screen and scrolled sideways.
- The company, role and free title were one-line inputs: a long name was cut off in the 15rem column.
- A long keyword's bubble could grow past its column.
- From 768px, the staggered card tabs were offset for a wide screen, and the « Langues » and « Loisirs » tabs went past the card's right edge.

## What to do instead

Every field the user types into wraps: `TextField` is a one-line textarea that grows in height (Enter does nothing, a pasted line break becomes a space), and fields and bubbles carry `min-w-0` and `wrap-anywhere`. The tabs are staggered only from `lg`. Check a screen with long texts at a phone's width and a wide one, not only with the demo's short ones.

## Prevention

Playwright test `long texts wrap inside their cards, on a phone and on a wide screen` in `apps/web/src/routes/cv/cv.e2e.ts`: no sideways scroll and no clipped field, at 360px and 1280px. It fails without the fix.
