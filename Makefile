PY := .venv/bin/python

.PHONY: setup up seed demo demo-video test test-cases traces show-data down

setup:            ## create the virtual environment and install packages
	python3.11 -m venv .venv
	$(PY) -m pip install -r requirements.txt
	test -f .env || cp .env.example .env

up:               ## start PostgreSQL and MongoDB
	docker compose up -d --wait

seed: up          ## load a fresh day of mock data
	$(PY) -m app.seed

demo: seed        ## fresh data, then the screen on http://localhost:8501
	$(PY) -m streamlit run ui.py --server.address localhost

demo-video: up    ## as demo, with 7 of the 10 calls already made
	$(PY) -m scripts.prepare_demo
	$(PY) -m streamlit run ui.py --server.address localhost

test: up          ## unit and flow tests, offline
	$(PY) -m pytest -q

test-cases: up    ## run the 8 cases with the model in .env and write RESULTS.md
	$(PY) -m scripts.run_cases

traces: up        ## send one successful and one failed trace to LangSmith
	$(PY) -m scripts.run_traces

show-data: up     ## print the SQL schedule, one Mongo document and the human cases
	$(PY) -m scripts.show_data

down:             ## stop the databases and delete their data
	docker compose down -v
