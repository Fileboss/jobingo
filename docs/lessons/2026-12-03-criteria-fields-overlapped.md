---
date: 2026-12-03
status: active
applies_when: Putting inputs, sliders or buttons in grid or flex columns, on any screen.
---

# A field in a column takes the column's width

## What happened

On « Objectifs », a criterion's name ran over its description, and the weight slider under the trash button. The inputs had no width, so they kept the browser's default one, wider than their `minmax(0, …)` column, and their grid cells did not shrink below it. The row's four columns also left the description too narrow on a tablet.

## What to do instead

Give a field in a grid or flex column `w-full min-w-0`, and its cell `min-w-0`. Lay out a row of fields by the width of its own card (`@container`), not the screen's, since a side column takes part of the screen. This is the same family as [Long texts wrap inside their card](2026-12-03-long-texts-overflowed-the-cv-form.md).

## Prevention

Playwright test `the parts of a criterion never overlap, at any width` in `apps/web/src/routes/objectifs/objectifs.e2e.ts`, from 360px to 1600px in a wide font. It failed at 640px before the fix.
