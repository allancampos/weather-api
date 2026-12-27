# Development

[Backend](#run-the-backend) · [Web app](#run-the-web-app) · [Tests](#check-the-code) ·
[Migrations](#change-the-database)

## Run the backend

You need [uv](https://docs.astral.sh/uv/), Docker and the `.env` file from the
[README](../README.md#run-it). uv installs Python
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

## Run the web app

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

## Check the code

Tests never call OpenWeather and need no real key or secret.

The integration tests use the PostgreSQL and Redis containers from
the first step. Each test that needs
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
simulated. You need the containers from the first step, and the browsers once:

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
- **WebKit runs over HTTPS**, for the reason given under [Run the web app](#run-the-web-app).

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
start the backend with your own key and the web app as described above, then run:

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
