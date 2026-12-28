# engineering-kit — Architecture

An [arc42](https://arc42.org/documentation/) description of `engineering-kit`: a small, harness-agnostic Agent Skills kit and deterministic Python CLI (`ekit`) for MADR/arc42 vertical-slice delivery and AST-based code-smell auditing.

## 1. Introduction and goals

`engineering-kit` provides two artifacts from one single source of truth:
- **31 Agent Skills** under `skills/<name>/SKILL.md` conforming strictly to the Agent Skills specification, installable into any compatible agent harness (`npx skills add dmenezesgabriel/engineering-kit --skill '*'`).
- **The `ekit` CLI** (`src/engineering_kit/`) packaged as a self-contained wheel (`uv tool install`) providing deterministic orientation (`ekit orient`), ADR indexing (`ekit adr-index`), doc-framework scaffolding (`ekit init`), doc-invariant drift checks (`ekit drift`), and multi-language code-smell scanners (`ekit check <smell>`).

### Quality goals

| Goal | What it means here |
| --- | --- |
| **Spec fidelity** | Every skill passes `skills-ref` (`scripts/validate-skills.sh`) with zero harness-specific frontmatter fields |
| **Determinism & low dependency footprint** | Wheel runtime dependencies stay minimal (`jinja2`, `tree-sitter-language-pack`), pinned by hash in `uv.lock`, and scanners emit machine-readable deterministic output |
| **Empirical rigor** | Skill descriptions and router changes are validated against held-out trigger and outcome evals (`evals/triggers/`) before adoption |
| **Strict code quality** | >=90% branch coverage, strict `pyright`, `ruff`, `bandit`, `vulture`, `radon`/`xenon`, `deptry`, and zero self-check findings from the `pass-through`, `swallowed-errors` and `tautological-assertions` scanners on non-test code. `nested-branches`, `feature-envy` and `train-wrecks` still report hits on that code; they are advisory and not gated (measure with `ekit check <smell> $(git ls-files 'src/*.py' 'skills/*.py' | grep -v /test_)`) |

### Out of scope

- Harness-specific plugins, prompt wrappers, or agent runtimes (those belong in `autopilot` or host configs).
- LLM-as-a-judge scoring inside deterministic CLI commands (`ekit drift`, `ekit check`, `ekit orient`).

## 2. Constraints

| Constraint | Source |
| --- | --- |
| Durable docs never cite ephemeral PRDs or gitignored reference checkouts | [ADR-0001](adr/0001-split-durable-decisions-from-ephemeral-build-evidence.md) |
| Every skill follows the Agent Skills spec (`skills/<name>/SKILL.md`, <=500 lines, references one level deep) | `CLAUDE.md` & `scripts/validate-skills.sh` |
| Every commit uses Conventional Commits (`cz check`) so `release-please` cuts versioned releases automatically | `README.md` & `.pre-commit-config.yaml` |
| `skills/` is the single source of truth bundled into `engineering_kit/_bundled/skills` at wheel build time | `pyproject.toml` |
| GitHub Actions workflows pin explicit LTS runners (`ubuntu-24.04`, never floating `ubuntu-latest`), 40-char action SHAs, default-deny `permissions: {}`, `persist-credentials: false`, explicit `timeout-minutes`, and Dependabot 7-day cooldowns | `.github/workflows/` & `.github/dependabot.yml` |

## 3. Context and scope

- **Developers & autonomous workers** invoke `ekit` on target repositories (directly, via `autopilot`'s `extends: integrations/autopilot/doc-framework.yaml`, pre-commit hooks, or the `spec-framework.yml` reusable workflow in `dmenezesgabriel/reusable-actions`, called from CI as in `skills/init-doc-framework/SKILL.md`).
- **Agent harnesses** (Claude Code, Devin, OpenCode, Antigravity, Cursor) discover skills from `skills/<name>/SKILL.md` and route through `engineering-mode`.
- **CI / release automation** validates every PR via `.github/workflows/ci.yml` and cuts versioned releases via `release-please` (`.github/workflows/release.yml`).

## 4. Solution strategy

- Keep skill definitions and standalone PEP 723 scripts under `skills/<name>/` so `npx skills` installs work directly from GitHub, while `hatchling` bundles the exact same tree (excluding tests, mutants, and caches) into `engineering_kit/_bundled/skills`.
- Load bundled scripts dynamically via `src/engineering_kit/_loader.py` and expose a thin flat dispatcher in `src/engineering_kit/cli.py`.
- Integrate with `autopilot` loosely through `integrations/autopilot/doc-framework.yaml` (`extends:`, `rules_files:`, and pre-finish `finish.checks` running `ekit drift`).

## 5. Building block view

- `skills/` — 31 Agent Skills: `engineering-mode` router, `tdd`, 20 `principle-*` skills, 6 `find-*` AST code-smell scanners (Python stdlib + tree-sitter for TS/JS/Java/Kotlin), and 3 doc-framework skills (`init-doc-framework`, `slice-session`, `find-doc-drift`).
- `src/engineering_kit/` — Installable Python package (`cli.py`, `_loader.py`, `__init__.py`, `test_cli.py`) exposing `ekit` / `engineering-kit` entry points.
- `integrations/` — Reusable overlays for `autopilot` and `pre-commit`. GitHub Actions CI lives in the external reusable workflow, not here, so every runner, timeout, and action pin is audited in one place.
- `evals/` — Trigger and outcome evaluation harness (`evals/triggers/`) with train/validation/fresh splits and deterministic outcome checks.
- `scripts/` — Skill validation (`validate-skills.sh`, `install-validator.sh`).

## 6. Runtime view

1. **Orientation (`ekit orient [root]`)** — Detects `docs/` or `maintainer/` layout, reads git state, locates the next `← next` backlog row and its slice PRD task checklist, lists the rows whose declared `Needs` have all shipped, and emits structured JSON.
2. **Drift check (`ekit drift [root] --rev HEAD --min-severity error`)** — Audits MADR sections, arc42 entry presence, backlog ledger hygiene, slice PRD links, and ephemeral reference rules; exits non-zero on violations.
3. **Code-smell check (`ekit check <smell> [paths...]`)** — Dispatches to the matching `find-*` script for Python/TS/JS/Java/Kotlin files.
4. **Scaffolding (`ekit init [root]`)** — Renders Jinja2 templates from `init-doc-framework/assets/templates/` without overwriting existing files unless `--force` is passed.

## 7. Deployment view

- Distributed as a Python wheel installed globally with `uv tool install git+https://github.com/dmenezesgabriel/engineering-kit` (producing `ekit` on `PATH`) and via `npx skills add dmenezesgabriel/engineering-kit --skill '*'`.

## 8. Cross-cutting concepts

- **Error handling:** Deterministic non-zero exit codes on invalid input or policy violations; never swallow parse or I/O errors silently.
- **Supply-chain hygiene:** `uv.lock` hash-pinned dependencies with `exclude-newer` cutoff and `no-build` wheel gating.
- **Testing:** `pytest` with branch coverage (`>=90%`), doctests, `unittest` per skill script, wheel smoke test, and opt-in mutation testing (`make mutmut`).

## 9. Architecture decisions

Recorded as MADR 4.0 documents under [`adr/`](adr/):

- [ADR-0001](adr/0001-split-durable-decisions-from-ephemeral-build-evidence.md) — split durable decisions from ephemeral build evidence.
- [ADR-0002](adr/0002-keep-per-skill-copies-of-shared-script-helpers.md) — keep per-skill copies of shared script helpers, enforced by parity tests.

## 10. Quality requirements

| Gate | Command | Pass criteria |
| --- | --- | --- |
| Full local gate | `make commit-check` | `pytest` (>=90% branch cov), `ruff`, strict `pyright`, `bandit`, `vulture`, `radon`, `xenon`, `deptry` all exit 0 |
| Full CI gate | `make check` | `make commit-check` + `pip-audit` exit 0 |
| Python 3.10 floor (CI job `python-floor`) | `make floor` | Every `skills/*/scripts` unittest suite passes on Python 3.10 |
| Skill spec validation | `scripts/validate-skills.sh` | All 31 skills valid (exit 0) |
| Doc invariants | `ekit drift . --min-severity error` | Exit 0 |
| Commit message format | `uv run --locked cz check --commit-msg-file <msg>` | Valid Conventional Commit |

## 11. Risks and technical debt

- Organic triggering of `/engineering-mode` on very short one-line requests remains below invoked routing (documented in `README.md` outcome evals); autonomous loops invoke `/engineering-mode` explicitly in `plan.stages.execute.send`.
- Global skill symlinks on a host point into the main checkout's `skills/`; autonomous loops working on `engineering-kit` run in a dedicated linked worktree (`engineering-kit-worker`) so live host skills stay stable until reviewed and merged.

## 12. Glossary

| Term | Meaning |
| --- | --- |
| Skill | A spec-compliant directory `skills/<name>/SKILL.md` with optional `scripts/` and `assets/` |
| Slice | One user-visible vertical capability closed by a verifiable demo |
| Drift | A deterministic violation of MADR, arc42, backlog, or lifetime-separation invariants |
