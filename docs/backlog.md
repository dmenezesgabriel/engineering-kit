# engineering-kit — Backlog

**Start here.** Entry point for every clean execution session.

| Need | Read |
| --- | --- |
| What to work on next | this file — the single row marked `open ← next` |
| How to build a slice | `docs/slices/SL-NNN-*.md`, written when picked up |
| Starting a new PRD | copy [`_TEMPLATE.md`](slices/_TEMPLATE.md) |
| Measured usability / quality gaps | [`research/gaps.md`](research/gaps.md) — every `GAP-NNN` |
| Why the system is shaped this way | [`architecture.md`](architecture.md) and [`adr/`](adr/) |
| Verification & quality gates | [`architecture.md`](architecture.md#10-quality-requirements) (§2 constraints, §10 gates) |

## Finding things — grep, don't read

Every doc is written to be grepped. IDs are unique tokens, facts sit on one line (no hard-wrapped paragraphs; one fact per table row), and file names are written in full.

| To find | Run |
| --- | --- |
| The next slice | `grep -n "← next" docs/backlog.md` |
| Everything about one slice | `grep -rn "SL-001" docs/` |
| Everything about one decision | `grep -rn "ADR-0001" docs/adr/ src/` |
| Every open gap | `grep -o "GAP-[0-9]*" docs/research/gaps.md \| sort -u` |
| Unchecked tasks in a PRD | `grep -n "\[ \]" docs/slices/SL-NNN-*.md` |

ID prefixes: `ADR-NNNN` decision · `SL-NNN` slice · `GAP-NNN` measured gap · `DEF-NNN` tracked defect or race · `R<n>` research session · `T<n>` task inside one PRD.

## Rules

- A **slice** is one user-visible capability crossing every needed layer, closed by a verifiable demo. Narrow the capability instead of cutting horizontally.
- **Finish what we started.** Keep `← next` on at most one open row; never open a new milestone while an earlier one has an `open` or `partial` slice.
- **Passing gates do not make a slice usable.** Record before/after measurements in the demo and track shipped-but-broken behavior as `GAP-NNN` rows in [`research/gaps.md`](research/gaps.md).
- A slice PRD is written when picked up and **deleted on ship** ([ADR-0001](adr/0001-split-durable-decisions-from-ephemeral-build-evidence.md)); promote lasting decisions into a MADR ADR or standalone code comment first.
- Put gate measurements in the **commit body**, never in this ledger. Edit rows in place; never append dated correction blocks.

## Phase 1 — Unified `ekit` CLI and Agent Skills Kit

### Exit demo — phase acceptance criteria

1. Build and install the `engineering-kit` wheel cleanly via `uv tool install`, verifying `ekit init`, `ekit orient`, `ekit adr-index`, `ekit drift`, `ekit check`, and `ekit skills`.
2. Pass `make commit-check`, `scripts/validate-skills.sh`, and `ekit drift . --min-severity error` with zero errors.

### Milestones

| Milestone | Capability | State |
| --- | --- | --- |
| Foundations | 31 Agent Skills, `ekit` Python CLI wheel, and `autopilot`/CI integrations | shipped |

### Active slices

| ID | Capability | State |
| --- | --- | --- |
| SL-001 | Unified `ekit` CLI wheel, 31 bundled skills, and `autopilot` `doc-framework.yaml` integration | shipped |

## Known debt

Tracked `DEF-NNN` defects, flakes, or deliberate deferrals (closed rows are edited in place or removed when resolved).

| Defect | Files | Owning slice |
| --- | --- | --- |
