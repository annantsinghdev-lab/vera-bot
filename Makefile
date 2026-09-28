.PHONY: install dev dev-stdlib test simulate review dataset load reset judge judge-full submission docker-build docker-run up down logs clean

PY ?= $(shell [ -x .venv/bin/python ] && echo $(CURDIR)/.venv/bin/python || echo python3)
BOT_URL ?= http://localhost:8080
DATA ?= magicpin-ai-challenge/dataset
CHALLENGE := magicpin-ai-challenge

install:
	python3 -m venv .venv
	.venv/bin/pip install -U pip
	.venv/bin/pip install -r requirements.txt
	@[ -f .env ] || cp .env.example .env
	@echo "Now edit .env (ANTHROPIC_API_KEY, TEAM_NAME, ...)"

dev:
	$(PY) -m uvicorn app.main:app --host 0.0.0.0 --port 8080 --workers 1

dev-stdlib:
	$(PY) -m app.server_stdlib --port 8080

test:
	LLM_DISABLED=1 DB_PATH= $(PY) -m unittest discover -s tests -t . -v

simulate:
	DB_PATH= $(PY) scripts/simulate.py --data $(DATA)

review:
	$(PY) scripts/review.py --data $(DATA) $(if $(NOW),--now $(NOW),)
	@echo "Open out/review.md"

dataset:
	$(PY) $(CHALLENGE)/dataset/generate_dataset.py --seed-dir $(CHALLENGE)/dataset --out expanded

load:
	BOT_URL=$(BOT_URL) $(PY) scripts/load_dataset.py --data $(DATA)

reset:
	curl -s -X POST $(BOT_URL)/v1/teardown; echo

# Official judge simulator via a wrapper that sets its config constants from .env (no file edits).
# It resets the bot first so re-runs aren't rejected (409) or suppressed as already-sent.
judge:
	$(PY) scripts/run_judge.py --url $(BOT_URL) --scenario $(or $(SCENARIO),all)

# Scores every composed message with the judge LLM (the 'all' scenario only checks reply flows)
judge-full:
	$(PY) scripts/run_judge.py --url $(BOT_URL) --scenario full_evaluation

submission:
	$(PY) scripts/make_submission.py --data expanded --out submission.jsonl

docker-build:
	docker build -t vera-bot .

docker-run:
	docker run --rm -p 8080:8080 --env-file .env -v $(PWD)/data:/srv/data vera-bot

up:
	docker compose up -d --build

down:
	docker compose down

logs:
	docker compose logs -f --tail=200 bot

clean:
	rm -rf out data/*.db* __pycache__ */__pycache__
