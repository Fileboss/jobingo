---
date: 2026-11-22
status: active
applies_when: working on reading or sending mail, the Échanges screen, the approval queue, or what the hosted release offers
---

# No mail in the hosted release

## Question

Whether the hosted release reads and sends mail for each account, which would mean one mailbox per account and its credentials stored on the server.

## Decision

Mail is switched off in the hosted release: no mailbox is read, nothing is sent, and the Échanges screen is not offered. Users paste offers, get their adapted CV and letter as files, and send them themselves. The mail code, the queue and the executor stay, and keep working locally.

## Why

It keeps the most valuable part of the app and avoids storing mail credentials for people who are not developers.
