# ATMOS

A weather platform with a reusable FastAPI backend and, from Phase 9, a React frontend.

**Status:** in development. The backend skeleton is in place: settings, structured logs, one error
format and a health check. Weather, accounts and the web app are not built yet.

## Run the backend

You need [uv](https://docs.astral.sh/uv/) and Docker. uv installs Python 3.14 if it is missing.

```bash
cp .env.example .env
docker compose up -d --wait        # PostgreSQL and Redis

cd backend
uv sync
uv run uvicorn --factory app.main:create_app --reload
```

- Health check: <http://localhost:8000/api/v1/health>
- Interactive API documentation: <http://localhost:8000/api/v1/docs>

## Check the code

The integration tests use the PostgreSQL and Redis containers started above.

```bash
cd backend
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv run mypy
```

To use other servers, set `TEST_DATABASE_URL` and `TEST_REDIS_URL`.

## Settings

Settings are environment variables, or lines in `.env` for local development. The app refuses to
start when a required one is missing or malformed.

| Name | Required | Default | Meaning |
| --- | --- | --- | --- |
| `DATABASE_URL` | Yes | | PostgreSQL address, starting with `postgresql+asyncpg://` |
| `REDIS_URL` | Yes | | Redis address, starting with `redis://` or `rediss://` |
| `APP_ENV` | No | `development` | `development`, `test` or `production`. Production logs are JSON |
| `LOG_LEVEL` | No | `INFO` | `DEBUG`, `INFO`, `WARNING` or `ERROR` |

## Backend layout

```text
backend/app/
  main.py      builds the application, opens and closes connections
  core/        settings, logging, database engine
  api/         routes, error handlers, request IDs
  services/    business rules, with no knowledge of HTTP
  domain/      our own types and errors
  cache/       Redis client
  schemas/     public response shapes
backend/tests/
  unit/        no network
  integration/ real PostgreSQL and Redis
```
