set shell := ["powershell.exe", "-NoLogo", "-Command"]

db-up:
    docker compose up -d db

migrate:
    cd backend; uv run alembic upgrade head

alembic-check:
    cd backend; uv run alembic check

backend-dev:
    cd backend; uv run uvicorn app.main:app --reload --port 8000

frontend-dev:
    cd School-Management-System; npm run dev

gen-api:
    cd School-Management-System; npm run gen:api

check:
    cd backend; uv run ruff check .
    cd backend; uv run ruff format --check .
    cd backend; uv run pyright
    cd backend; uv run pytest -q
    cd School-Management-System; npm run typecheck
    cd School-Management-System; npm test

build-sidecar:
    cd backend; uv run python ../scripts/build_sidecar.py
