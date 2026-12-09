# Common developer tasks. Run `make help` to list them.
.PHONY: help setup model backend frontend start test lint format build skills misconceptions problems package-linux docs eval benchmark loadtest

OLLAMA_MODEL ?= qwen2.5:1.5b
# Where `make start` listens. ARCX_HOST=0.0.0.0 is hub mode (needs ARCX_ADMIN_PIN).
ARCX_HOST ?= 127.0.0.1
ARCX_PORT ?= 8000

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-10s\033[0m %s\n", $$1, $$2}'

setup: ## Install backend and frontend dependencies
	cd backend && uv sync
	cd frontend && npm ci
	@test -f backend/.env || cp backend/.env.example backend/.env

model: ## Download the default local model with Ollama
	ollama pull $(OLLAMA_MODEL)

backend: ## Run the API on http://localhost:8000 (auto-reload)
	cd backend && uv run fastapi dev main.py

frontend: ## Run the web app on http://localhost:5173
	cd frontend && npm run dev

test: ## Run backend and frontend tests
	cd backend && uv run pytest
	cd frontend && npm test

lint: ## Check backend code style
	cd backend && uv run ruff check . && uv run ruff format --check .

format: ## Auto-format backend code
	cd backend && uv run ruff check --fix . && uv run ruff format .

skills: ## Check the skill map files and list skills in teaching order
	cd backend && uv run python -m services.skill_map

misconceptions: ## List how many mistakes each skill recognises (aim: 3)
	cd backend && uv run python -m services.misconceptions

docs: ## Preview the documentation site on http://localhost:8001 (needs uv)
	uvx --with-requirements docs/requirements.txt mkdocs serve -a localhost:8001

problems: ## Print sample problems for every skill
	cd backend && uv run python -m services.problems

eval: ## Score the AI model on the evaluation set (slow; needs Ollama). See backend/eval/run.py
	cd backend && uv run python -m eval.run

benchmark: ## Measure this computer and the AI's speed (a few minutes; needs Ollama)
	cd backend && uv run python -m eval.benchmark

loadtest: ## 40 simulated learners on a test server for 60 s; fails if p95 is over 300 ms
	cd backend && uv run python ../scripts/load_test.py --clients 40 --duration 60 --max-p95-ms 300

build: ## Build the frontend for production
	cd frontend && npm run build

start: build ## Build the app and run everything on http://localhost:8000 (one process)
	cd backend && ARCX_HOST=$(ARCX_HOST) ARCX_PORT=$(ARCX_PORT) \
		uv run fastapi run main.py --host $(ARCX_HOST) --port $(ARCX_PORT)

# Version for packages: VERSION=0.5.0 make package-linux. Defaults to backend/pyproject.toml.
VERSION ?= $(shell sed -n 's/^version = "\(.*\)"/\1/p' backend/pyproject.toml)

package-linux: build ## Build the Linux .deb in dist/ (see docs/RELEASING.md)
	cd backend && uv run --group packaging pyinstaller ../packaging/arcx.spec \
		--distpath ../dist --workpath ../build --noconfirm
	packaging/linux/build-deb.sh $(VERSION)
