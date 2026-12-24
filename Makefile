export PYTHONPATH = src
DBT = uv run dbt build --project-dir dbt --profiles-dir dbt --log-path dbt/logs

.PHONY: all data build report test smoke
all: data build report
data:
	sh scripts/download.sh
build:
	LGD_DB=$(CURDIR)/lgd.duckdb $(DBT)
report:
	uv run python -m lgd.report
test:
	uv run ruff check .
	uv run pytest -q
# the whole pipeline on synthetic data, no download
smoke:
	uv run python scripts/make_sample.py
	LGD_DB=$(CURDIR)/smoke.duckdb $(DBT) --vars '{raw_glob: data/sample/*.csv}'
	LGD_DB=$(CURDIR)/smoke.duckdb LGD_REPORTS=$(CURDIR)/data/smoke_report LGD_SMOKE=1 uv run python -m lgd.report
