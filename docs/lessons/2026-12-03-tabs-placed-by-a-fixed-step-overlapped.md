---
date: 2026-12-03
status: active
applies_when: Laying out staggered tabs, labels or any element placed after text whose width depends on the font, or choosing the interface's font.
---

# Place an element after text by the text's real width, not a fixed step

## What happened

In production, the empty « Mon CV » binder showed its tabs overlapping: « Expériences » ran under « Projets », « Compétences » under « Loisirs ». Each tab was shifted by a fixed 7.25rem, and a label wider than that ran under the next one. The interface's font, `Ysabeau Variable`, was declared but not loaded then, so a Mac fell back to Avenir Next, which is wider. It is bundled since 2026-12-09, but the fallback still shows while it loads.

## What to do instead

Never place an element after text with a fixed step sized for one font. Let the layout measure: the empty binder puts hidden copies of the earlier labels before each tab, so a tab starts where the previous ones end, in any font. Test a layout that depends on text width with a wider font forced on the page.

## Prevention

Playwright test `the tabs of the empty binder never overlap, even in a wide font` in `apps/web/src/routes/cv/cv.e2e.ts`, which forces Verdana with letter spacing. It fails on the old fixed step.
