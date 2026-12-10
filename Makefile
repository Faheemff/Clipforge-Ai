.PHONY: dev up down logs test

dev:
	@docker compose up --build

up:
	@docker compose up --build -d

down:
	@docker compose down

logs:
	@docker compose logs -f --tail=100

test:
	@cd apps/api && python -m pytest
