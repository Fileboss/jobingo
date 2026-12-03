---
date: 2026-12-03
status: active
applies_when: A screen has a form the user can leave without saving, or a change touches how the app treats unsaved input on navigation, reload or logout.
---

# Unsaved input stays as it was when the user changes screens

## Question

A tester reported that changing screens in the app lost what had been typed and not saved, with no warning. The options were to warn before leaving, or to keep the input.

## Decision

Keep it. Every form's unsaved input is kept when the user leaves its screen and put back, as it was, when they return, with a notice saying so and a way back to the saved version. A form that was open (an offer's correction, a message being written) reopens. Cancelling a form drops its input. A save drops it too.

The input is kept in memory only, for the life of the browser tab: never on the server or in the browser's storage. Logging out forgets it, and so does a login by another account. A reload or a closed tab still asks first, as the browser does.

## Why

The user wants the input kept, not only a warning.
