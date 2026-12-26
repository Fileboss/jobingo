---
date: 2026-12-23
status: active
applies_when: Changing a default model or setting, refusing a configuration at startup, or writing « Upgrading » in the changelog.
---

# A setting refused at startup says which line to change

## What happened

The writing tasks moved to Sonnet 5.6, which cannot run with thinking off. A configuration that still held `LLM_WRITING_THINKING=off` stopped the API at startup, with « cannot run with thinking off » at the end of a long traceback, and the changelog only warned those who set `LLM_MODEL_WRITING`.

## What to do instead

A refused setting names the line and the value to write. When a default changes, « Upgrading » covers each setting that conflicts with it, not only the one that names the model.

## Prevention

`test_llm_client.py` checks that the message names the setting.
