PY ?= python
export PYTHONPATH := src

.PHONY: setup load analyses test all clean
setup:     ## install dependencies
	$(PY) -m pip install -r requirements.txt
load:      ## generate the 3 daily extracts and load them one after another (dbt build per day)
	$(PY) -m dvstar.pipeline
analyses:  ## run analyses/*.sql and write docs/analysis_results.md
	$(PY) scripts/run_analyses.py
test:      ## end-to-end tests (runs the 3 loads in a temp folder, ~30 s)
	$(PY) -m pytest -q
all: load analyses test
clean:
	rm -rf data/raw/day_* data/raw/ground_truth.json data/warehouse/*.duckdb data/warehouse/dbt_target data/warehouse/dbt_logs .pytest_cache
