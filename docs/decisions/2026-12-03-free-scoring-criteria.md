---
date: 2026-12-03
status: active
applies_when: Changing which criteria rate an offer, their weights, the scoring presets, the minimum salary filter, or making the app fit a profile that is not a developer's.
---

# The user writes their own scoring criteria, starting from presets per profile

## Question

The fit score was built on three fixed criteria (mission, stack technique, culture). « Stack technique » makes no sense outside software, and the app should open to other profiles. How flexible should the criteria be: free criteria with presets, a fixed catalogue to tick, or a rename? And how far should this step go?

## Decision

- The user defines their criteria on the Objectifs screen: a name, what it judges, and a weight from 0 to 5, from one to six criteria. Presets per profile fill them in to start with (tech, généraliste, commercial, soin et social, stage ou alternance). The tech preset is the former three criteria, so existing objectives keep their meaning.
- The model rates each criterion from 0 to 10; code computes the fit as their weighted average, as before. Each score stores the criteria it was computed with, names and weights included, so an old score still explains itself.
- The salary keeps its own score (see the two-scores decision). The minimum salary filter accepts any amount, 0 € included.
- This step covers the scoring only. The CV selection and the letter prompts are opened to other profiles in a later step.

## Why

The user chose free criteria with presets, and to limit this step to the scoring. For the salary, they only asked that 0 € a year can be entered.
