param(
  [ValidateSet("sync", "quality", "test", "backfill", "transform", "graph", "checks", "stats", "api", "dashboard", "up", "down")]
  [string]$Task = "quality"
)

$ErrorActionPreference = "Stop"
$repo = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $repo
$uvCommand = Get-Command uv -ErrorAction SilentlyContinue
$uv = if ($uvCommand) { $uvCommand.Source } else { Join-Path $env:USERPROFILE '.local\bin\uv.exe' }
if (-not (Test-Path -LiteralPath $uv)) { throw "uv was not found. Install it with the official uv installer." }

switch ($Task) {
  "sync" { & $uv sync --all-groups }
  "quality" { & $uv run ruff check .; & $uv run mypy src; & $uv run pytest }
  "test" { & $uv run pytest }
  "backfill" { docker compose run --rm api python -m secopgraph.cli backfill }
  "transform" { docker compose run --rm api dbt build --project-dir dbt --profiles-dir dbt }
  "graph" { docker compose run --rm api python -m secopgraph.cli graph }
  "checks" { docker compose run --rm api python -m secopgraph.cli checks }
  "stats" { docker compose run --rm api python -m secopgraph.cli stats }
  "api" { & $uv run uvicorn secopgraph.api:app --app-dir src --host 0.0.0.0 --port 8000 }
  "dashboard" { & $uv run streamlit run app/dashboard.py }
  "up" { docker compose up -d --build }
  "down" { docker compose down }
}
