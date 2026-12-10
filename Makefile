.PHONY: dev up down logs test test-api test-web test-e2e format

dev:
	@docker compose up --build

up:
	@docker compose up --build -d

down:
	@docker compose down

logs:
	@docker compose logs -f --tail=100

test:
	@$(MAKE) test-api
	@$(MAKE) test-web

test-api:
	@cd apps/api && python -m pytest

test-web:
	@cd apps/web && npm run test && npm run lint && npm run typecheck

test-e2e:
	@cd apps/web && npm run test:e2e

format:
	@cd apps/api && ruff format app tests
	@cd apps/web && npm run format
