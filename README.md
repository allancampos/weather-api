# ATMOS

[![CI](https://github.com/allancampos/weather-api/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/allancampos/weather-api/actions/workflows/ci.yml)

A weather platform: a FastAPI backend that any client can use, and a React web app that is its first
client. Search for a city, see its weather now and for five days, save favourites and look back at your
searches.

![The dashboard: Los Angeles now under a blue sky, its next five days, five favourite cities and recent searches](docs/images/dashboard.webp)

**Read more:** [API](docs/api.md) · [Architecture](docs/architecture.md) ·
[Development and tests](docs/development.md) · [Put it online](docs/deployment.md)

## Features

- **Weather now**: temperature, conditions, humidity, wind, pressure, visibility, sunrise and sunset.
- **Five days** in steps of three hours, on the city's own clock, in °C or °F.
- **Accounts** with a dashboard, up to ten favourite cities, and a search history.
- **Light and dark**, on phones and large screens, and built for keyboards and screen readers too.

And behind the screen:

- **It survives failures.** When OpenWeather is down, you see the last known weather, marked as such.
  When Redis is down, everything still works, only slower.
- **It saves calls.** Weather is cached in Redis, and simultaneous requests share one call.
- **The OpenWeather key never reaches the browser**, the logs or the Docker images.
- **Sessions can be ended.** Refresh tokens are replaced at each use, and a stolen one is noticed.
- **Every pull request is tested** against a real PostgreSQL and Redis, and in three browser engines.

| Weather details | On a phone, dark |
| --- | --- |
| ![Wellington: the weather now, five days, and today in steps of three hours](docs/images/weather.webp) | <img src="docs/images/phone-dark.webp" width="300" alt="Tokyo at night, on a phone in the dark theme"> |

![The landing page: the sky over five cities at this moment](docs/images/landing.webp)

<sub>The screenshots show the real app with simulated weather. In use, weather data is provided by
[OpenWeather](https://openweathermap.org/).</sub>

## Architecture

```mermaid
flowchart LR
    browser[Web app in the browser] --> web[Nginx]
    mobile[Future mobile app] -.-> web
    web -->|/api| api[FastAPI]
    api --> postgres[(PostgreSQL)]
    api --> redis[(Redis)]
    api -->|with the API key| openweather[OpenWeather]
```

Routers handle HTTP and call services, which hold the rules. Services call repositories, the cache and the
weather provider. OpenWeather's format never leaves its own folder, so another provider means another
folder. [Architecture](docs/architecture.md) explains the request flow, the tables, the sessions and the
decisions.

## Technology

| Part | Built with |
| --- | --- |
| Backend | Python 3.14, FastAPI, Pydantic 2, SQLAlchemy 2.1 async, Alembic, HTTPX |
| Data | PostgreSQL 18, Redis 8 |
| Web app | React 19, TypeScript 6, Vite 8, Tailwind CSS 4, React Router 8, TanStack Query 5 |
| Tests | pytest, Vitest, React Testing Library, Mock Service Worker, Playwright |
| Quality | Ruff, mypy, ESLint, Prettier |
| Delivery | Docker Compose, Nginx, Caddy, GitHub Actions |

## Run it

You need a current version of Docker, and a free
[OpenWeather API key](https://home.openweathermap.org/api_keys). A new key can take up to two hours to
start working.

```bash
cp .env.example .env               # then fill in OPENWEATHER_API_KEY and JWT_SECRET
docker compose up -d --build --wait
```

Open <http://localhost:8080>. In Safari, add `--profile https` after `docker compose` and open
<https://localhost> instead. The certificate is made on your own computer, so Safari warns you once.

```text
browser ── https ── web ── api ── postgres
          (Caddy)  (Nginx)    └── redis
```

| Container | Does |
| --- | --- |
| `web` | Serves the web app, and passes everything under `/api` on to `api` |
| `migrate` | Brings the tables up to date, then stops. `api` waits for it |
| `api` | The backend. It keeps nothing itself, so `--scale api=3` works |
| `postgres`, `redis` | The data and the cache. `web` cannot reach them |
| `https` | Optional, with `--profile https`. Gets a certificate and renews it |

| To | Run |
| --- | --- |
| Read the logs | `docker compose logs -f api` |
| Update after a change | `docker compose up -d --build --wait` |
| Stop, and keep the data | `docker compose --profile https down` |
| Stop, and **delete** the data | `docker compose --profile https down --volumes` |

If something does not start, `docker compose logs migrate api` says why. Usually a setting is missing.

To change the code, see [Development](docs/development.md).

## API

| Endpoint | Login | Does |
| --- | --- | --- |
| `GET /weather/search?city=` | | Finds up to five places |
| `GET /weather/current?city=` | | The weather now |
| `GET /weather/forecast?city=` | | Five days |
| `GET`, `POST /weather/favourites` | Yes | Lists or saves favourite cities |
| `DELETE /weather/favourites/{city_id}` | Yes | Removes one |
| `GET`, `POST /weather/history` | Yes | Reads or records searches |
| `POST /auth/register`, `/login`, `/refresh`, `/logout` | | Accounts and sessions |
| `GET /users/me` | Yes | Your profile |
| `GET /health` | | The state of the API, PostgreSQL and Redis |

All paths start with `/api/v1`. Try them at <http://localhost:8080/api/v1/docs> while the app runs. The
[API guide](docs/api.md) has the responses, error codes and limits, and how a mobile app logs in.

## OpenWeather

The app uses three products of the free plan: current weather, the five-day forecast and geocoding.
Create a key at [OpenWeather](https://home.openweathermap.org/api_keys) and put it in `.env` as
`OPENWEATHER_API_KEY`.

- **The free plan allows 60 calls a minute.** The backend stops itself at 50.
- **If weather stays unavailable**, look for `openweather_key_rejected` in `docker compose logs api`. The
  key is wrong, or not active yet.
- **Their licence asks for a visible credit.** It is in the footer of the web app. Keep it there.

## Settings

Settings are environment variables, or lines in `.env` for local development. The app refuses to
start when a required one is missing or malformed.

| Name | Required | Default | Meaning |
| --- | --- | --- | --- |
| `DATABASE_URL` | Yes | | PostgreSQL address, starting with `postgresql+asyncpg://` |
| `REDIS_URL` | Yes | | Redis address, starting with `redis://` or `rediss://` |
| `OPENWEATHER_API_KEY` | Yes | | Sent only from the backend to OpenWeather, and never logged |
| `JWT_SECRET` | Yes | | Signs the access tokens. At least 32 bytes |
| `APP_ENV` | No | `development` | `development`, `test` or `production`. Production logs are JSON |
| `LOG_LEVEL` | No | `INFO` | `DEBUG`, `INFO`, `WARNING` or `ERROR` |

Behind a proxy, the backend also needs `FORWARDED_ALLOW_IPS`. See
[Behind a proxy](docs/deployment.md#behind-a-proxy).

Docker Compose sets `APP_ENV`, `DATABASE_URL`, `REDIS_URL` and `FORWARDED_ALLOW_IPS` by itself, and
reads these from `.env`:

| Name | Default | Meaning |
| --- | --- | --- |
| `WEB_PORT` | `8080` | Port of the web app on this machine |
| `POSTGRES_PASSWORD` | `atmos` | Letters and digits only. PostgreSQL reads it at the first start only |
| `SITE_ADDRESS` | `localhost` | Domain of the `https` container |
| `HTTPS_BIND` | `127.0.0.1` | Who can reach it. `0.0.0.0` means everyone |
| `IMAGE_PREFIX`, `IMAGE_TAG` | `atmos`, `local` | Which images to run |

The `web` image has three settings: `API_ADDRESS`, `TRUSTED_PROXY` and `PORT`. `frontend/Dockerfile`
explains them.

## Database migrations

With Docker, the `migrate` container brings the tables up to date at each start. By hand:

```bash
cd backend
uv run alembic upgrade head
```

[Change the database](docs/development.md#change-the-database) explains how to write a new one.

## Tests

No automated test calls OpenWeather, and none needs a key.

```bash
docker compose up -d --wait postgres redis
cd backend && uv sync && uv run pytest -n 4 --cov
```

```bash
cd frontend
npm ci
npm test                           # the web app alone
npx playwright install             # once
npm run e2e                        # both together, in three browser engines
```

[Check the code](docs/development.md#check-the-code) explains what each kind of test is for, and which
checks the pipeline runs.
