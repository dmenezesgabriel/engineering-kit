---
status: accepted
date: 2026-12-23
---

# ADR-0002 — Keep per-skill copies of shared script helpers

## Context and Problem Statement

The `find-*` scanners, `find-doc-drift` and `slice-session` each ship a standalone Python script under `skills/<name>/scripts/`. About 295 lines are identical across the six scanners (`main`, `_scan_file`, `source_files`, `node_text`, `_function_name`, `MissingTreeSitter`, `_LANGUAGES`, `_SKIP_DIRS`, and others), and `find_doc_drift.py` and `slice_orient.py` share eight identical helpers (`_clean_item_id`, `_configured_list`, `_configured_path`, `_first_existing`, `_git_output`, `_is_separator_row`, `_load_config`, `_split_row`) plus the regexes and `CONFIG_FILE_NAME` they read.

Copying has a measured cost. Commits `dbc8f4f`, `1950d2a` and `6c45004` each made the same edit to four scanners, and `7d8a63f` had to make the same fix in both backlog parsers. The two parsers (`find_doc_drift.parse_backlog_rows` and `slice_orient.parse_backlog_items`) also drifted: over 20,000 random tables they disagreed on 1,088, for example header `| Status | # | Slice |` with row `| x | SL-001 |`, where drift returned `SL-001` and orient returned nothing. They agreed on all 20 real backlogs, so the drift never showed up in practice.

Constraint: each skill must run standalone after `npx skills add --skill X`, which copies only that skill's directory. A module shared across skill directories would be missing from a single-skill install.

## Decision Drivers

- A skill installed alone must work without files from any other skill.
- Fixing one bug should not require remembering every copy.
- Divergence between copies must be caught by a gate, not by a reviewer's memory.

## Considered Options

- Shared module imported by every script (for example `skills/_shared/`)
- Vendor the shared module into each skill at build time (generated copies)
- Keep hand-maintained per-skill copies and enforce parity with tests

## Decision Outcome

Chosen option: "Keep hand-maintained per-skill copies and enforce parity with tests", because it is the only option that keeps every skill directory self-contained without adding a generation step to the repository.

### Consequences

- Good, because `npx skills add --skill X` installs a skill that runs on its own.
- Good, because a copy that drifts fails `make commit-check` with a message naming the helper and the files that differ.
- Bad, because the same edit is still made N times; the test only catches the copy you forgot.
- A future reader will be tempted to extract a shared module. Do not: it breaks single-skill installs. Revisit only if a build step can vendor the shared code into each skill directory (see Option B).
- Helpers that are not yet identical (`discover_layout`, `RepoLayout`, `_rel`, the per-language `_*_params` in `find-feature-envy` and `find-pass-through-functions`) are deliberately not pinned. Add a helper to the parity list in the same change that makes its copies identical.

### Confirmation

- `src/engineering_kit/test_skill_copy_parity.py` asserts each listed helper is `ast.unparse`-identical across its copies.
- `src/engineering_kit/test_backlog_parser_parity.py` runs both backlog parsers over shared fixtures, including rows shorter than the header, and asserts they return the same rows.

Both run under `pytest`, so `make commit-check` and CI enforce them.

## Pros and Cons of the Options

### Option A: Shared module imported by every script

- Good, because one edit fixes every consumer.
- Bad, because `npx skills add --skill X` copies only `skills/X/`, so the import fails in a single-skill install.

### Option B: Vendor the shared module into each skill at build time

- Good, because there is one source and installs stay self-contained.
- Bad, because it adds a generator and generated files that reviewers must trust, and the Agent Skills spec defines no such step.

### Option C: Keep hand-maintained per-skill copies and enforce parity with tests

- Good, because skills stay self-contained and readable as plain files.
- Bad, because every shared edit lands N times.

## More Information

Related: [ADR-0001](0001-split-durable-decisions-from-ephemeral-build-evidence.md). Revisit if the Agent Skills spec gains a way to share files between skills.
