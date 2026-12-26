---
date: 2026-12-03
status: superseded
applies_when: Deleting an offer, correcting what the extraction read from one, or deciding what happens to an offer an application follows.
---

# Offers can be deleted from the table and corrected by hand, but not while an application follows them

Superseded by [2026-12-23-delete-an-offer-with-its-application.md](2026-12-23-delete-an-offer-with-its-application.md).

## Question

The extraction can miss a field (a salary that the offer states, for one), and some offers are not worth keeping. Should the user be able to delete an offer from the Offres table and correct its extracted fields? And what should deleting an offer that an application follows do: refuse, or delete it anyway and leave the application without the offer's text?

## Decision

- Each row of the Offres table has a delete button, confirmed by a second click. The offer's page has one too. The offer goes with its scores.
- An offer that an application follows (not deleted) cannot be deleted: the button is disabled and the API answers 409, saying to delete the application first. The adapted CV and the letter are written from the offer's text.
- The offer's page has a « Corriger l'offre » form with every extracted field. The user's values replace the stored ones. A later source still only fills what is empty.

## Why

The user asked for both. Refusing the deletion of a followed offer was the recommended option, so that an application never silently loses the text its documents are written from.
