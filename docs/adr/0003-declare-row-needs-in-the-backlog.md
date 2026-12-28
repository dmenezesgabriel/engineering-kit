---
status: accepted
date: 2026-12-27
---

# ADR-0003 — Declare in the backlog which rows must ship first

## Context and Problem Statement

The backlog names one next row, which is enough for one worker. Two workers need to know which rows can be built at the same time, and nothing in the ledger said so.

Working it out from the prose was measured on 2026-12-27. For 88 rows of a real backlog, a model given only the backlog as it stood when each row was written found 26 of the 64 dependencies on unshipped rows, marked 1 as unsure and missed 37 without a warning; 27 rows had at least one missed. For 16 of the 37 the missed row was not the one just before in the list, so keeping list order would not have caught them either. A review of a second real backlog also found groups of rows that build on nothing of each other's but edit the same files.

## Decision Drivers

- A missed dependency must stop a row from starting, never start it too early.
- Existing backlogs keep working unchanged.
- Any script can read the answer without a model.

## Considered Options

- An optional `Needs` column, reviewed by whoever writes the row
- A model infers the dependencies when a worker asks for a row
- Keep strict list order

## Decision Outcome

Chosen option: "An optional `Needs` column", because it is the only option where an unanswered question is visible: a blank cell means nobody has reviewed the row, and such a row is never offered for parallel work.

A cell holds `none`, or the ids of the rows that must ship first, separated by commas. A row must ship first when this one builds on it or when both edit the same files.

### Consequences

- Good, because `ekit orient` lists `ready_items` and `ekit drift` rejects an unknown id, a cycle and a row shipped before its need.
- A need counts as met only when its state is `shipped`, alone or followed by `— <note>`; wording such as `shipped (partly)` holds the row back.
- Good, because a backlog without the column behaves as before, with no ready rows.
- Bad, because someone must review each row, and a wrong `none` is not detected.
- A future reader will be tempted to fill blank cells automatically. A model may propose them; a review must accept them.
- `← next` stays on at most one row: it is the order for a single worker, not a lock.

### Confirmation

`skills/find-doc-drift/scripts/test_find_doc_drift_backlog.py`, `skills/slice-session/scripts/test_slice_orient.py` and the parser parity tests of [ADR-0002](0002-keep-per-skill-copies-of-shared-script-helpers.md).
