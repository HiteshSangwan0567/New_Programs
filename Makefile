.PHONY: validate test lint check

validate:
	python3 scripts/validate_specs.py

test:
	@if python3 -m pytest --version >/dev/null 2>&1; then \
		python3 -m pytest -v; \
	else \
		PYTHONPATH="$$(python3 -c 'import site; print(":".join(site.getsitepackages()))')" pytest -v; \
	fi

lint:
	ruff check apps/api connectors workers scripts ai/evaluation

check: validate lint test
