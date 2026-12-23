---
date: 2026-12-23
status: active
applies_when: Filtering or comparing places, or writing a hard filter that eliminates on a text comparison.
---

# A place filter works on distance, not on the city's name

## What happened

The filter « Paris » eliminated an offer in Bagneux, a few kilometres away: the place was compared as text.

## What to do instead

Compare places by distance, in code. When a place is unknown or ambiguous, keep the offer: a filter eliminates only on a known value that fails it.

## Prevention

To come with the fix: ticket 6 of `docs/briefs/testers-feedback-0.4.md`.
