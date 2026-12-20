# Targets available now. Engine targets (sim, sim-suite, dev, twilio-point, check, report, …) land in Milestone M1.
.PHONY: help kit-check transcripts-check docs docs-build

PY ?= python3

help:
	@echo "kit-check          validate personas/* against personas/_schema/*"
	@echo "transcripts-check  validate tests/transcripts/*.yaml structure"
	@echo "docs               serve the docs site at http://127.0.0.1:8000"
	@echo "docs-build         build the docs site strictly (fails on warnings)"

kit-check:
	$(PY) scripts/kit_check.py

transcripts-check:
	$(PY) scripts/transcripts_check.py

docs:
	mkdocs serve

docs-build:
	mkdocs build --strict
