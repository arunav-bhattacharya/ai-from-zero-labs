# Makefile: short commands for the course. Run them from the repo root.
# Type `make` to see this list.
.PHONY: help setup doctor up oracle down logs psql models

help: ## list the commands
	@grep -E '^[a-z]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  make %-7s %s\n", $$1, $$2}'

setup: ## create .venv and install the Python libraries
	uv sync

doctor: ## check the whole setup (prints a checklist)
	@if command -v uv >/dev/null 2>&1; then uv run python doctor.py; else python3 doctor.py; fi

up: ## start Postgres (pgvector) and Phoenix in containers
	docker compose up -d --wait

oracle: ## also start Oracle Database Free (about 2 GB of RAM)
	docker compose --profile oracle up -d --wait

down: ## stop all containers (your data is kept)
	docker compose --profile oracle down

logs: ## follow the container logs
	docker compose --profile oracle logs -f --tail=50

psql: ## open a SQL prompt in Postgres
	docker compose exec postgres psql -U course -d course

models: ## pull the course's two local models into Ollama
	ollama pull qwen3.5:4b
	ollama pull nomic-embed-text
