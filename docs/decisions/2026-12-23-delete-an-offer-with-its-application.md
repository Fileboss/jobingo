---
date: 2026-12-23
status: active
applies_when: Deleting an offer, correcting what the extraction read from one, or deciding what happens to the application that follows an offer.
---

# An offer is deleted with its application, after an explicit confirmation

## Question

An offer that an application follows could not be deleted: the application had to go first. Should it stay so?

## Decision

- The delete button is always there and active, in the Offres table and on the offer's page.
- When an application follows the offer, the confirmation says so clearly and lists every application that will be deleted with it. Without one, the short confirmation stays.
- Still true from the previous decision: the offer's page has a « Corriger l'offre » form with every extracted field, whose values replace the stored ones, and a later source only fills what is empty.

## Why

The user finds the refusal in the way. A clear warning protects as well, without the detour.
