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
    cd frontend; npm run dev

gen-api:
    cd frontend; npm run gen:api

check:
    cd backend; uv run ruff check .
    cd backend; uv run ruff format --check .
    cd backend; uv run pyright
    cd backend; uv run pytest -q
    cd frontend; npm run typecheck
    cd frontend; npm test

build-sidecar:
    cd backend; uv run python ../scripts/build_sidecar.py

package-desktop:
    cd backend; uv run python ../scripts/build_sidecar.py
    cd frontend; npm run tauri -- build
