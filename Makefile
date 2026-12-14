.PHONY: all fixtures audit test

all: fixtures audit test

fixtures:
	python generate/generate_fixtures.py

audit:
	python -m hubspot_audit --out output

test:
	python -m pytest
