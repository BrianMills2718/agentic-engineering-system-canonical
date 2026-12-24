# AES canonical checks (delegates to cross-platform `python -m lockstep.plumbing.verify`).

PYTHON ?= $(if $(wildcard .venv/Scripts/python.exe),.venv/Scripts/python.exe,$(if $(wildcard .venv/bin/python),.venv/bin/python,python3))

# --- During Implementation ---
.PHONY: test test-quick check check-full check-trace check-copies check-source-order check-format check-doc-facts refresh-doc-facts

# pytest and mypy run through $(PYTHON), which prefers .venv, so a
# clean clone that followed the README's install uses the venv's tools.
test:  ## Run pytest
	$(PYTHON) -m pytest tests/ -v

test-quick:  ## Run pytest (no traceback)
	$(PYTHON) -m pytest tests/ -q --tb=no

CHECK_TEST_SCOPE ?= changed
FORMAT_BASE ?= origin/main
TRACE_ACCEPTED ?= docs/planning/trace-accepted.txt
TRACE_NOW ?= .trace-now.txt
TRACE_REPO ?= .

check:  ## Cross-platform fail-fast format/type checks first, then configurable pytest scope (CHECK_TEST_SCOPE=changed|full; FORCE_FULL_CHECK=1 for full)
	@$(PYTHON) -m lockstep.plumbing.verify --base "$(FORMAT_BASE)" --scope "$(CHECK_TEST_SCOPE)"

check-full:  ## make check with full test suite plus the slow end-to-end tests (used by gates-nightly)
	@$(PYTHON) -m lockstep.plumbing.verify --step full --base "$(FORMAT_BASE)"

check-trace:  ## Trace findings must equal $(TRACE_ACCEPTED): a new finding fails, and a fixed one must leave the list
	@$(PYTHON) -m lockstep.plumbing.verify --step trace --trace-accepted "$(TRACE_ACCEPTED)" --trace-now "$(TRACE_NOW)" --trace-repo "$(TRACE_REPO)"

check-copies:  ## A planned file's plan copy must be current and a fixed: file must have one (spec lockstep-checks)
	@$(PYTHON) -m lockstep.plumbing.verify --step copies || (echo "check-copies: the project check did not run" && exit 1)

check-source-order:  ## Every requirement states its rule before its Source: line (spec lockstep-checks)
	@$(PYTHON) -m lockstep.plumbing.verify --step source-order || (echo "check-source-order: the sources check did not run" && exit 1)

check-format:  ## The code2 format checks: import contracts, Source lines, front matter, tests first, changed requirements, suppressions, whole-tree, prior-art, maintainability, seams
	@$(PYTHON) -m lockstep.plumbing.verify --step format --base "$(FORMAT_BASE)"

check-doc-facts:  ## Read-only freshness of declared facts, without whole-tree projection
	@$(PYTHON) -m lockstep.plumbing.verify --step doc-facts

refresh-doc-facts:  ## Refresh declared facts and generated projections using the current checkout
	@$(PYTHON) -m lockstep.cli refresh
