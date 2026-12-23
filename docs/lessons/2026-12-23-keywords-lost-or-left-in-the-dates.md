---
date: 2026-12-23
status: active
applies_when: Reading or writing CV keywords, or adding a rule on what a typed value may hold.
---

# One rule says what a keyword is, and nothing typed is dropped

## What happened

On an experience, `#3D`, `#R&D` or keywords separated by commas stayed in the end date, and a bubble such as `3D` was removed on save. The text format, the form's fields and the bubbles each had their own idea of a keyword.

## What to do instead

Define what a value may hold once, and use it in both views of the CV. What cannot be read stays visible, with a diagnostic: it is never dropped. Try real keywords from several trades, not only a developer's.

## Prevention

`test_keywords_of_any_trade_are_read_in_both_views_and_never_left_in_the_dates` and its neighbours in `tests/test_cv_fields.py`. The rule is `clean_tag` in `domain/profile.py`, and a keyword that cannot be read gets the `invalid_tag` diagnostic on its line.
