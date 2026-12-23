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

A job area that is no town (« Saint-Quentin-en-Yvelines », « La Défense ») needs an entry in `_TOWN_ALIASES` (`domain/places.py`): the start of its name can be another town, far away.

## Prevention

`test_a_place_accepts_what_is_around_it` in `tests/test_objectives.py`, on suburbs, homonyms, postal codes, regions and places abroad.
