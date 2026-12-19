# engineering-kit — Measured gaps ledger

**Ephemeral.** Delete this file when every `GAP-NNN` below is closed and re-measured.

Each gap records a real, measured defect or usability shortfall behind passing tests — never speculation. Tag the owning slice (`SL-NNN`) so `grep -n "GAP-001"` connects the gap, the PRD, and the closing measurement.

## Method

- Skill trigger & outcome measurements: `python3 -I evals/triggers/run_triggers.py` and `python3 -I evals/triggers/run_outcomes.py` (see `README.md`).
- Deterministic quality & doc hygiene: `make commit-check`, `scripts/validate-skills.sh`, and `ekit drift . --min-severity warning --summary`.

## Gaps

| ID | Area | Measured symptom & evidence | Owning slice | State |
| --- | --- | --- | --- | --- |
