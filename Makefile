.PHONY: help dev-api dev-ai dev-web dev-worker dev-mobile docker-up docker-down docker-ai-up docker-ai-down migrate docker-migrate create-migration test ruff check arch-check lint web-lint web-check verify gen-api-types deslop deslop-full deslop-baseline

help:
	@echo "Available commands:"
	@echo "  make dev-api        - Start local FastAPI server (uvicorn)"
	@echo "  make dev-ai         - Start AI microservice (apps/ai-service/app/main.py)"
	@echo "  make dev-worker     - Start background task worker"
	@echo "  make dev-web        - Start frontend dev server (Next.js)"
	@echo "  make dev-mobile     - Start Flutter web dev server"
	@echo "  make docker-up      - Start full stack in background with Docker Compose"
	@echo "  make docker-down    - Stop and remove Docker Compose containers"
	@echo "  make docker-ai-up   - Start AI microservice container with Docker Compose"
	@echo "  make docker-ai-down - Stop AI microservice container"
	@echo "  make migrate        - Run database migrations (alembic upgrade head)"
	@echo "  make create-migration DESC=\"msg\" - Create a new migration revision"
	@echo "  make test           - Run backend test suite"
	@echo "  make ruff           - Format and fix python code with ruff"
	@echo "  make check          - Run static type checking (mypy)"
	@echo "  make arch-check     - Check module boundaries & layers (import-linter)"
	@echo "  make lint           - Run backend formatting, linting, and type checking"
	@echo "  make web-lint       - Format and lint frontend code (Prettier + ESLint)"
	@echo "  make web-check      - Run frontend TypeScript type checking (tsc)"
	@echo "  make verify         - Format, lint, arch-check, and type-check entire source (backend + web)"
	@echo "  make gen-api-types  - Export FastAPI OpenAPI schema and generate FE TypeScript types"
	@echo "  make deslop         - Check for new architectural slop (Python + TS, using allowlists)"
	@echo "  make deslop-full    - Run full unfiltered architectural audit (Python + TS)"
	@echo "  make deslop-baseline - Refresh .deslop-please.allow baselines"

dev-api:
	uv run --no-sync uvicorn apps.api.main:app --host 0.0.0.0 --port 8000 --reload

api-dev: dev-api

dev-ai:
	PYTHONPATH=. uv run --no-sync --extra ai uvicorn --app-dir apps/ai-service app.main:app --host 0.0.0.0 --port 8005 --reload

ai-dev: dev-ai

dev-worker:
	uv run --no-sync python apps/worker/main.py

dev-web:
	cd ./web && pnpm dev

dev-collab:
	HOST=0.0.0.0 PORT=1234 npx y-websocket

dev-mobile:
	cd ./mobile && flutter run -d web-server --web-port 8085 --web-hostname 0.0.0.0 --dart-define=API_BASE_URL=http://127.0.0.1:8888

docker-up:
	docker compose up -d --build

docker-down:
	docker compose down

docker-ai-up:
	docker compose --profile ai up -d --build ai-service

docker-ai-down:
	docker compose stop ai-service && docker compose rm -f ai-service

migrate:
	uv run --no-sync alembic upgrade head

docker-migrate:
	docker compose exec api alembic upgrade head

create-migration:
	@if [ -z "$(DESC)" ]; then echo "Error: Please specify DESC, e.g., make create-migration DESC=\"add new table\""; exit 1; fi
	uv run --no-sync alembic revision --autogenerate -m "$(DESC)"

test:
	uv run --no-sync pytest tests/

ruff:
	uv run --no-sync ruff format .
	uv run --no-sync ruff check --fix .

check:
	uv run --no-sync mypy core modules apps

arch-check:
	uv run --no-sync lint-imports

lint: ruff check arch-check

web-lint:
	cd ./web && ./node_modules/.bin/eslint src/ --fix && ./node_modules/.bin/eslint src/

web-check:
	cd ./web && ./node_modules/.bin/tsc --noEmit

verify: ruff check arch-check web-lint web-check

gen-api-types:
	uv run --no-sync python scripts/export_openapi.py web/openapi.json
	cd ./web && if [ -x ./node_modules/.bin/openapi-typescript ]; then ./node_modules/.bin/openapi-typescript openapi.json -o src/lib/api-types.d.ts; else npx --yes openapi-typescript@7.6.1 openapi.json -o src/lib/api-types.d.ts; fi

DESLOP_BIN := $(shell command -v deslop-please 2>/dev/null || echo "$$HOME/.local/bin/deslop-please")
DESLOP_PY_PKGS := apps core modules tests

deslop:
	@if [ ! -x "$(DESLOP_BIN)" ]; then echo "Error: deslop-please not found. Install via: curl -fsSL https://raw.githubusercontent.com/deterministic-machines/deslop-please/main/install.sh | sh"; exit 1; fi
	@for pkg in $(DESLOP_PY_PKGS); do \
		echo "=== deslop-please (py: $$pkg) ==="; \
		"$(DESLOP_BIN)" $$pkg --lang py --allow .deslop-please.allow || exit 1; \
	done
	@echo "=== deslop-please (ts: web) ==="
	cd ./web && "$(DESLOP_BIN)" --lang ts --allow .deslop-please.allow

deslop-full:
	@if [ ! -x "$(DESLOP_BIN)" ]; then echo "Error: deslop-please not found. Install via: curl -fsSL https://raw.githubusercontent.com/deterministic-machines/deslop-please/main/install.sh | sh"; exit 1; fi
	@status=0; \
	for pkg in $(DESLOP_PY_PKGS); do \
		echo "=== deslop-please full (py: $$pkg) ==="; \
		"$(DESLOP_BIN)" $$pkg --lang py || status=1; \
	done; \
	echo "=== deslop-please full (ts: web) ==="; \
	(cd ./web && "$(DESLOP_BIN)" --lang ts) || status=1; \
	exit $$status

deslop-baseline:
	@if [ ! -x "$(DESLOP_BIN)" ]; then echo "Error: deslop-please not found. Install via: curl -fsSL https://raw.githubusercontent.com/deterministic-machines/deslop-please/main/install.sh | sh"; exit 1; fi
	"$(DESLOP_BIN)" --lang py --update-allow .deslop-please.allow
	@grep -v ' plane[./]' .deslop-please.allow > .deslop-please.allow.tmp && mv .deslop-please.allow.tmp .deslop-please.allow
	cd ./web && "$(DESLOP_BIN)" --lang ts --update-allow .deslop-please.allow
