# Quality gate for the find-* skill scripts and evals tooling.
# Everything resolves from uv.lock (hash-verified wheels; see [tool.uv] guards).
UV = uv run --locked

.PHONY: sync test lint types security audit actions deadcode deps complexity shell floor check commit-check mutmut validate

sync:
	@uv sync --locked

test:
	@$(UV) pytest

lint:
	@$(UV) ruff check .

types:
	@$(UV) pyright

security:
	@$(UV) bandit -c pyproject.toml -r src skills evals

audit:
	@$(UV) pip-audit

# GitHub Actions / dependabot config security audit.
actions:
	@$(UV) zizmor .github

deadcode:
	@$(UV) vulture

deps:
	@$(UV) deptry .

# Worst block today is C(18) (`_kotlin_kind`); the gate blocks D+ and keeps the average at A.
# radon reports only B+ blocks (agent-token-efficient); xenon enforces.
complexity:
	@$(UV) radon cc src skills evals/triggers/run_triggers.py evals/triggers/run_outcomes.py evals/triggers/outcome_checks.py -a -n B -i mutants
	@$(UV) xenon --max-absolute C --max-modules C --max-average A -e "*/mutants/*" src skills evals/triggers/run_triggers.py evals/triggers/run_outcomes.py evals/triggers/outcome_checks.py

shell:
	@$(UV) shellcheck scripts/*.sh .githooks/pre-commit .githooks/commit-msg

# Run every skill script suite on the oldest interpreter the PEP 723 headers promise.
# The project venv is Python 3.11+, so --no-project resolves a bare 3.10 with only the script deps.
FLOOR_PYTHON = 3.10
floor:
	@for d in skills/*/scripts; do \
		echo "== $$d"; \
		(cd "$$d" && uv run --no-project --python $(FLOOR_PYTHON) --with tree-sitter==0.26.0 --with tree-sitter-language-pack==1.22.1 --with jinja2==3.1.6 python -I -m unittest discover -s .) || exit $$?; \
	done

# Full gate; `audit` hits the network, so run deliberately rather than per-commit.
check: test lint types security deadcode deps complexity shell audit actions

# Fast deterministic subset wired into both pre-commit configs.
commit-check: test lint types security deadcode deps complexity shell actions

# Mutation testing is slow (~minutes per script) — run deliberately, not per-commit.
# Runs per-skill from each scripts/ dir (see setup.cfg for why cwd matters).
mutmut:
	@for d in skills/*/scripts; do \
		echo "== $$d"; \
		(cd "$$d" && uv run mutmut run && uv run mutmut results) || exit $$?; \
	done

validate:
	@scripts/validate-skills.sh
