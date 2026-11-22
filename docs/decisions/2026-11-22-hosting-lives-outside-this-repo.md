---
date: 2026-11-22
status: active
applies_when: working on deployment, the server, the domain, TLS, the reverse proxy or backups
---

# The server, the domain and backups live in the user's infrastructure repository

## Question

How much of the hosting this repository should hold.

## Decision

This repository ships what is needed to run the app on a server: an image, an example Docker Compose file and an example environment file, with no domain, server or secret of the user's in them. The server, the domain, the reverse proxy and TLS, and the database backups belong to the user's separate infrastructure repository.

Backups matter, since the database will hold real data from other people: the release plan names them as a prerequisite, done there.

## Why

The user already runs their servers from that repository.
