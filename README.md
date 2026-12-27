# ATMOS

[![CI](https://github.com/allancampos/weather-api/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/allancampos/weather-api/actions/workflows/ci.yml)

A weather platform with a reusable FastAPI backend and a React frontend.

**Status:** in development. Search for a city, see its weather now and for five days, create an
account, save favourite cities and look back at your searches.

## Run everything with Docker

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

## Run the backend for development

You need [uv](https://docs.astral.sh/uv/), Docker and the `.env` file from above. uv installs Python
3.14 if it is missing.

```bash
docker compose up -d --wait postgres redis

cd backend
uv sync
uv run alembic upgrade head        # create or update the tables
uv run uvicorn --factory app.main:create_app --reload
```

- Health check: <http://localhost:8000/api/v1/health>
- Interactive API documentation: <http://localhost:8000/api/v1/docs>

## Run the web app for development

You need [Node.js](https://nodejs.org/) 22.22.2 or newer, 26 LTS recommended, and the backend running.

```bash
cd frontend
npm ci
npm run dev
```

Open <http://localhost:5173>. Use that address and not `127.0.0.1`: the login cookie needs HTTPS, and
Chrome and Firefox make an exception for `localhost` only.

Safari makes no exception, so every reload would log you out. Run `npm run dev:https` instead and open
<https://localhost:5173>. The certificate is made on your own computer, so Safari warns you once.

Vite passes every request under `/api` on to `http://127.0.0.1:8000`. Set `API_URL` for another
address. The web app never contacts OpenWeather and has no API key.

## Weather endpoints

All paths start with `/api/v1/weather`. No login is needed.

| Endpoint | Returns |
| --- | --- |
| `GET /search?city=Dublin` | Up to five matching places |
| `GET /current?city=Dublin` | The weather now |
| `GET /forecast?city=Dublin` | Five days, each with a summary and three-hour steps |

`current` and `forecast` also accept `lat` and `lon` instead of `city`, which is how to choose between
cities that share a name. Add `units=imperial` for Fahrenheit and miles per hour.

Errors are `application/problem+json`, and clients should branch on `code`. Any endpoint that reads a
body can also answer 400 `bad_request`, when the body cannot be read as text.

| Status | Code | Meaning |
| --- | --- | --- |
| 404 | `city_not_found` | No such place |
| 422 | `validation_error` | A parameter is missing or invalid |
| 429 | `rate_limited` | More than 60 weather requests in a minute from one address. `Retry-After` says when to try again |
| 502 | `provider_unavailable` | OpenWeather cannot be reached, or failed |
| 502 | `provider_bad_response` | OpenWeather sent something unexpected |
| 503 | `provider_quota_exceeded` | Too many calls. `Retry-After` says when to try again |
| 503 | `provider_misconfigured` | OpenWeather refuses the API key |
| 504 | `provider_timeout` | OpenWeather took too long |

## Accounts

All paths start with `/api/v1`.

| Endpoint | Needs | Returns |
| --- | --- | --- |
| `POST /auth/register` | `email`, and a `password` of 12 to 128 characters | 201 and the new user |
| `POST /auth/login` | `email` and `password` | 200 and the tokens |
| `POST /auth/refresh` | Refresh token | 200 and new tokens |
| `POST /auth/logout` | Refresh token | 204, also without a session |
| `GET /users/me` | Access token | 200 and your profile |

Login gives two tokens:

| | Access token | Refresh token |
| --- | --- | --- |
| Used for | Protected endpoints, as `Authorization: Bearer …` | Getting the next access token |
| Valid for | 15 minutes | 14 days, or until it is used |
| Format | Signed JWT | Random text, stored as a hash |

- **Browsers** get the refresh token in an `HttpOnly` cookie, which scripts cannot read. The cookie is
  `Secure`, so it needs HTTPS. Chrome and Firefox also accept it on `localhost`, Safari does not.
- **Native apps** send `X-Client-Type: native` at login and get the refresh token in the body. They
  send it back as `{"refresh_token": "…"}`.
- **A used refresh token** works for 10 more seconds. After that, using it again ends the session,
  because someone may have stolen it.
- **After logout**, an access token still works until its 15 minutes are over.
- **Proxies** must pass on the original `Host` header. Requests under `/auth` are refused when the
  browser's `Origin` does not match it.

| Status | Code | Meaning |
| --- | --- | --- |
| 401 | `invalid_credentials` | Wrong email or password |
| 401 | `invalid_refresh_token` | The session has ended. Log in again |
| 401 | `not_authenticated` | The access token is missing, invalid or expired |
| 403 | `cross_origin_request` | The request came from a page on another website |
| 409 | `email_taken` | The email has an account already |
| 429 | `rate_limited` | More than 5 logins a minute for one email, or 20 logins and registrations a minute, from one address |
| 503 | `database_unavailable` | PostgreSQL cannot be reached |

## Favourites and history

All of these need `Authorization: Bearer <access_token>`, and only ever show or change your own data.
The paths start with `/api/v1/weather`.

| Endpoint | Does |
| --- | --- |
| `GET /favourites` | Lists your favourite cities, in the order you added them |
| `POST /favourites` | Saves a city. The body is one result of `/search`, unchanged |
| `DELETE /favourites/{city_id}` | Removes one. `city_id` is the `id` from the list |
| `GET /history?limit=20&cursor=` | Reads your searches, newest first, up to 100 at a time |
| `POST /history` | Records a search. The body is `{"query": "dublin", "place": <search result>}` |

- **Favourites** are limited to ten, because the dashboard fetches the weather of each one.
- **Recording a search** is a separate request, so that refreshing a page does not add to the
  history. Send it once, when the user picks a place. The server adds the temperature in °C and the
  condition. Both are `null` when no weather was available.
- **The same place again** within 10 minutes updates the entry and returns 200 instead of 201.
- **For the next page**, send `meta.next_cursor` as `cursor`. It is `null` on the last page.

| Status | Code | Meaning |
| --- | --- | --- |
| 401 | `not_authenticated` | The access token is missing, invalid or expired |
| 404 | `favourite_not_found` | You have no favourite with this ID |
| 409 | `already_favourite` | You have saved this place already |
| 409 | `favourite_limit_reached` | You have ten favourites. Remove one first |
| 422 | `validation_error` | A value is missing or invalid. `errors` says which |
| 429 | `rate_limited` | Recording a search counts towards the 60 weather requests a minute |
| 503 | `database_unavailable` | PostgreSQL cannot be reached |

## Caching

Weather is stored in Redis, so a repeated request is answered without calling OpenWeather.

| What | Fresh for | Kept for |
| --- | --- | --- |
| Current weather | 10 minutes | 1 hour |
| Forecast | 30 minutes | 3 hours |
| Places | 30 days | 30 days |
| A search without a match | 10 minutes | 10 minutes |

- **Keys** contain the coordinates and the units, for example
  `atmos:v1:current:53.3498:-6.2603:metric`.
- **Expiry** is automatic. Weather that is no longer fresh is fetched again, and Redis deletes it
  when its time is up. Nothing has to be cleared by hand.
- **When OpenWeather fails**, weather that is still kept is returned with `meta.stale` set to `true`.
  `meta.fetched_at` says how old it is.
- **When Redis fails**, every request goes to OpenWeather, and Redis is tried again after 30 seconds.
- **At most 50 calls a minute** go to OpenWeather, because its free plan allows 60.

To watch it work, set `LOG_LEVEL=DEBUG` and look for `cache_hit` and `cache_miss`. To see or empty
the cache, run these from the repository root:

```bash
docker compose exec redis redis-cli --scan --pattern "atmos:*"
docker compose exec redis redis-cli flushdb
```

## Check the code

Tests never call OpenWeather and need no real key or secret.

The integration tests use the PostgreSQL and Redis containers started above. Each test that needs
tables gets its own temporary database, and Redis tests stay out of database 0, so your
development data is never touched.

```bash
cd backend
uv run pytest -n 4                 # four tests at a time; leave out -n 4 to run them in order
uv run pytest -n 4 --cov           # also shows which lines no test runs
uv run ruff check .
uv run ruff format --check .
uv run mypy
```

To use other servers, set `TEST_DATABASE_URL` and `TEST_REDIS_URL`. The tests delete every key that
starts with `atmos:` in that Redis database. With `-n`, each process needs a Redis database of its
own (15, 14, 13 and so on), so `TEST_REDIS_URL` works only without it.

### How the tests are organised

| Kind | Runs against | Answers |
| --- | --- | --- |
| `tests/unit` | Nothing outside the process | Is this rule, conversion or error right? |
| `tests/integration` | Real PostgreSQL and Redis | Do the parts work together, from HTTP request to response? |
| `tests/integration/test_server.py` | A real server too | Does the app start, and does a whole visit work? |

- **Only OpenWeather is replaced**, at the network edge, by `tests/openweather.py`. Our client, its
  error handling and its conversions run for real. PostgreSQL and Redis are never replaced, because
  constraints, locks and expiry are what those tests are about.
- **Every test starts clean.** The migrations run once, and each test gets a copy of the result.
- **Some tests guard the future.** They fail when a new endpoint needs no login and is not on the
  public list, when a new error has no HTTP status, or when a model changes without a migration.
- **Warnings are errors**, so a forgotten connection or an outdated call fails the run.
- **Coverage below 95% fails** a run with `--cov`. It proves only that a line ran, not that a test
  would notice a mistake in it.

### The web app

These tests run in Node.js, without a browser or a backend:

```bash
cd frontend
npm test                           # or: npm run test:watch
npm run coverage
npm run lint
npm run format:check
npm run build                      # checks the types too
```

The tests open real pages with their real hooks, and use them the way a person does: by label, button
and keyboard. Only the network is replaced, by [Mock Service Worker](https://mswjs.io/). A request
that no test expects fails that test.

`src/api/schema.ts` holds the TypeScript types of the API. After changing a request or response in
the backend, start it and run `npm run generate:api`. The build then fails wherever the web app no
longer fits.

### Both together, in real browsers

[Playwright](https://playwright.dev/) opens the built web app in Chromium, Firefox and WebKit, the
engine of Safari. The backend, PostgreSQL and Redis behind it are real, and only OpenWeather is
simulated. You need the containers from above, and the browsers once:

```bash
cd frontend
npx playwright install             # once, and after updating Playwright
npm run e2e                        # starts and stops the servers by itself
npm run e2e -- --project chromium  # one browser only
npm run e2e -- --ui                # watch each step
```

- **Your development data is safe.** The tests use ports 8100, 4180 and 4181, a database called
  `atmos_e2e` that is rebuilt at every start, and Redis database 1.
- **Every test is a different visitor**, with its own address and account. The tests can run side by
  side, and the limits per visitor stay switched on.
- **WebKit runs over HTTPS**, for the reason given under [Run the web app for development](#run-the-web-app-for-development).

On Linux, `WEB_IMAGE=atmos-web:local npm run e2e` tests the web app from its Docker image, with the
rules of Nginx and its security policy. The pipeline does the same.

### The containers

A few checks of what only the real containers can show: the network between them, the migrations, and
that visitors cannot escape the limits by inventing an address. They ask for no weather:

```bash
docker compose up -d --build --wait
cd frontend && npm run e2e:stack
```

### With real weather

The simulated replies are written from OpenWeather's documentation. To check that the real ones match,
start the backend with your own key and the web app as described at the top, then run:

```bash
cd frontend
npm run e2e:live                   # APP_URL=https://localhost:5173 for dev:https
```

It opens the pages of eight places, creates no account and makes about 25 calls to OpenWeather. It is
never part of the automated tests.

### On GitHub

`.github/workflows/ci.yml` runs all of the above for every pull request, except the check with real
weather. It needs no secrets.

After a merge into `main`, it also publishes the two images that were just tested, as
`ghcr.io/allancampos/atmos-api` and `ghcr.io/allancampos/atmos-web`. Each has the tag `main` and one
with the full name of the commit.

## Put it online

Any Linux server with Docker and an x86-64 processor can run the published images. Point your domain
at the server, copy `docker-compose.yml` to it, and write a `.env` beside it:

```bash
OPENWEATHER_API_KEY=…
JWT_SECRET=…                       # a new one: openssl rand -base64 48
POSTGRES_PASSWORD=…                # openssl rand -hex 24. Choose it before the first start
SITE_ADDRESS=weather.example.com
HTTPS_BIND=0.0.0.0                 # open ports 80 and 443 to everyone
IMAGE_PREFIX=ghcr.io/allancampos/atmos
IMAGE_TAG=…                        # the full name of a commit on main
```

```bash
docker compose --profile https pull
docker compose --profile https up -d --no-build --wait
```

- **To update**, or to go back, change `IMAGE_TAG` and run both commands again. Going back does not
  undo a migration.
- **Private images** need `docker login ghcr.io` first. GitHub makes new images private.
- **Back up** the database yourself, for example with `pg_dump`.
- **On a managed platform**, run both images there with the settings below, and run
  `alembic upgrade head` in the `api` image before each release. The web app and the API must share one
  address, and each proxy must name only the one in front of it as trusted.

## Change the database

The tables are defined in `backend/app/models/`. After changing a model, write a migration for it:

```bash
cd backend
uv run alembic revision --autogenerate -m "add a display name"
uv run alembic upgrade head
```

Read the generated file before you run it. Alembic does not notice changed check
constraints, and it treats a renamed column as one dropped and one added, which would lose its data.
A test fails if the migrations and the models disagree.

| Command | Effect |
| --- | --- |
| `uv run alembic upgrade head` | Apply every migration that has not run yet |
| `uv run alembic downgrade -1` | Undo the last one. This deletes the data in anything it removes |
| `uv run alembic current` | Show which migration the database is at |
| `uv run alembic upgrade head --sql` | Print the SQL without running it |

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

Behind a proxy, the backend also needs `FORWARDED_ALLOW_IPS`, a setting of Uvicorn: the address of
that proxy. Without it, all visitors share one limit. With `*`, anyone who reaches the backend directly
can invent an address.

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

## Backend layout

```text
backend/app/
  main.py        builds the application, opens and closes connections
  core/          settings, logging, passwords and tokens, rate limits, database engine and sessions
  models/        database tables
  api/           routes, error handlers, request IDs
  services/      business rules, with no knowledge of HTTP
  repositories/  database queries
  domain/        our own types and errors
  providers/     OpenWeather client, and the interface any weather source must match
  cache/         Redis client, cache keys and lifetimes
  schemas/       public response shapes
backend/alembic/
  versions/      one file per change to the tables
backend/tests/
  unit/          no network
  integration/   real PostgreSQL and Redis
  e2e/           the server behind the browser tests, with simulated weather
```

## Frontend layout

```text
frontend/src/
  main.tsx       starts the application
  routes.tsx     which page belongs to which address
  Providers.tsx  what every page can use: queries, session and preferences
  api/           requests, errors, the session and the generated types
  hooks/         weather, places, favourites and history, through TanStack Query
  contexts/      login state, units and theme
  components/    account, layout, places, weather, and ui for the basic building blocks
  pages/         one file per page
  lib/           plain functions: units, city clocks, sky colours, the course of the sun
  test/          made-up replies and helpers for tests
frontend/e2e/    browser tests of the web app and the backend together
frontend/nginx/  the web server of the Docker image, and its security headers
```

- **Three kinds of state, one owner each.** TanStack Query owns what comes from the backend, context
  owns the session, units and theme, and a component owns what only it needs.
- **The access token is kept in memory only.** The refresh token is in a cookie that scripts cannot
  read. On a 401, the API client gets a new access token once and repeats the request.
- **Interface colours are neutral.** Colour means weather: the sky over a city at this moment, or a
  temperature.
