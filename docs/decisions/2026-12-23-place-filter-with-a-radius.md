---
date: 2026-12-23
status: active
applies_when: Working on the place filter of the objectives, or on how places are compared.
---

# The place filter takes a radius, 30 km by default

## Question

The filter compares city names as text, so « Paris » eliminated an offer in a nearby suburb.

## Decision

A place accepts what is around it, within a radius of 30 km by default. A list of towns per place, « Paris » standing for its suburbs, was studied (ticket 6 of `docs/briefs/testers-feedback-0.4.md`) and set aside: the user chose the radius alone.

## Why

Someone who looks for a job in a city also takes its close suburbs.
