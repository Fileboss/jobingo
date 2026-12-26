---
date: 2026-12-23
status: active
applies_when: Setting a text size on an input or a textarea, or changing the interface's font.
---

# A larger text in a field needs a line height that follows

## What happened

The company's name in the CV form had a vertical scrollbar. `@tailwindcss/forms` fixes a textarea's line height at 24 px, and the 22 px Ysabeau needs 26. It appeared when 0.3.1 loaded the real font: the fallback font fitted.

## What to do instead

Set the line height with the size, relative to it. After a font change, measure the fields again: `scrollHeight` must not exceed `clientHeight`. On macOS the scrollbar can stay hidden, so looking is not enough.

## Prevention

Playwright test `no field of the form scrolls, with a short name or one that wraps` in `apps/web/src/routes/cv/cv.e2e.ts`. It measured 26 > 24 px before the fix.
