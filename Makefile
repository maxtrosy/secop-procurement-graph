.PHONY: up down backfill transform graph test api dashboard
up:
	docker compose up -d --build
down:
	docker compose down
backfill:
	docker compose run --rm api python -m secopgraph.cli backfill
transform:
	docker compose run --rm api dbt build --project-dir dbt --profiles-dir dbt
graph:
	docker compose run --rm api python -m secopgraph.cli graph
test:
	uv run pytest
api:
	docker compose up -d postgres
	uv run uvicorn secopgraph.api:app --app-dir src --host 0.0.0.0 --port 8000
dashboard:
	uv run streamlit run app/dashboard.py
