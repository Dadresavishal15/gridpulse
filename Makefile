PYTHON ?= .venv/bin/python

.PHONY: setup lint test live compose verify
setup:
	sh scripts/setup.sh
lint:
	$(PYTHON) -m ruff check .
	$(PYTHON) -m ruff format --check .
test:
	$(PYTHON) -m pytest -v
live:
	$(PYTHON) -m gridpulse.cli run
compose:
	docker compose config --quiet
	docker compose up -d
verify:
	$(PYTHON) -m gridpulse.cli verify
