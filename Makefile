# Distroless runtime benchmark — GNU Make entrypoint
# Usage: make | make bench | make report | make help

.PHONY: all bench report help

PYTHON ?= python3
SCRIPTS := scripts

all: bench

bench:
	$(PYTHON) $(SCRIPTS)/benchmark.py

report:
	$(PYTHON) $(SCRIPTS)/regenerate_cve_breakdown.py

help:
	@echo "Targets:"
	@echo "  make / make bench  — полный прогон (build → smoke → grype → report)"
	@echo "  make report        — пересобрать reports/latest.md из reports/raw"
	@echo "  make agent-workflows — сгенерировать agent entry points"
	@echo "  make check-agent-workflows — проверить drift и regression cases"
	@echo "  make help          — эта справка"
	@echo ""
	@echo "Env: PLATFORM PORT SMOKE_RETRIES SMOKE_SLEEP (пробрасываются в benchmark.py)"

.PHONY: agent-workflows check-agent-workflows
agent-workflows:
	$(PYTHON) $(SCRIPTS)/sync_agent_workflows.py --write

check-agent-workflows:
	$(PYTHON) $(SCRIPTS)/sync_agent_workflows.py --check
	$(PYTHON) -m unittest discover -s tests -p test_agent_workflows.py -v

# Local build/publication independent of GitHub Actions.
include mk/images.mk
