---
id: 2026-12-09-commit-the-update-changes-3
type: thread
status: closed
date: 2026-12-09
title: commit the update changes
outcome: "spec changed [[C-013]]"
---
# commit the update changes

## Human
> commit the update changes

## Claude
Committed `scripts/yo`, refreshed by `yo init . --update` after [[C-012]]. No spec change.

## Human (notes for the proposal)
> the auto update commit

## Proposal
[[C-013]]: `yo init --update` makes one commit (`update: yo init --update`) of the files it changed, but only if the git tree was clean before; with a dirty tree it commits nothing and says so, so your own uncommitted work is never swept in.
