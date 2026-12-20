CALLER ?= sam

.PHONY: check sim sim-suite dev docs docs-build
check:
	uv run ruff check
	uv run ruff format --check
	uv run pytest -q
sim:
	uv run python -m levi.sim --caller "$(CALLER)"
sim-suite:
	uv run pytest tests/test_engine.py -q
dev:
	uv run uvicorn levi.server:create_app --factory --host 127.0.0.1 --port 8080 --workers 1 --ws websockets-sansio
docs:
	npm --prefix docs run dev
docs-build:
	npm --prefix docs run build
