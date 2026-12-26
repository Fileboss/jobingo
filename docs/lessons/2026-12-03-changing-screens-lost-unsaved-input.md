---
date: 2026-12-03
status: active
applies_when: Adding or changing a form in the client, or a component that holds input the user has not saved.
---

# A form keeps its unsaved input through `Unsaved`

## What happened

A tester reported that changing screens lost what had been typed and not saved, without warning. Only the CV and the identity warned, and only on a reload: navigating inside the app dropped every form's input.

## What to do instead

Give every form an `Unsaved` (`lib/unsaved/unsaved.svelte.ts`), or for an editor class the same `keep` and `take`: call `loaded()` once the stored values are in, `saved()` after a save, `abandon()` on cancel, and show `RestoredNotice` when `restored`. A form that opens on demand reopens when `has(key)` says input was left. Four things went wrong, and the code now guards them:

- An editor left before its load ended kept its empty form, which then replaced the stored values: keep only once loaded.
- Logout cleared the memory before the screen it left had kept its input: clear after the navigation.
- On cancel, writing the stored values back was not enough, since a bound number field handed its text back on the way out: cancel marks the form abandoned.
- A form closed by its own save looked unsaved, since a component's end reads a `$state` as it was before the update that ends it. After a letter block was saved, the next new block opened with its text (reported on 2026-12-23): `Unsaved` compares with a plain field there. A test that adds two items in a row checks that the second form opens empty.

## Prevention

Playwright tests: `src/routes/unsaved.e2e.ts` (every main screen, the text mode, going back to the saved version, a save, a conflict, logout) the offer correction in `src/routes/offres/offres.e2e.ts`, and new blocks in a row in `src/routes/blocs/blocs.e2e.ts`.
