param(
  [ValidateSet("sync", "quality", "test", "backfill", "transform", "graph", "api", "dashboard", "up", "down")]
  [string]$Task = "quality"
)

$ErrorActionPreference = "Stop"
$repo = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $repo

switch ($Task) {
  "sync" { uv sync --all-groups }
  "quality" { uv run ruff check .; uv run mypy src; uv run pytest }
  "test" { uv run pytest }
  "backfill" { uv run python -m secopgraph.cli backfill }
  "transform" { docker compose run --rm api dbt build --project-dir dbt --profiles-dir dbt }
  "graph" { uv run python -m secopgraph.cli graph }
  "api" { uv run uvicorn secopgraph.api:app --app-dir src --host 0.0.0.0 --port 8000 }
  "dashboard" { uv run streamlit run app/dashboard.py }
  "up" { docker compose up -d --build }
  "down" { docker compose down }
}
