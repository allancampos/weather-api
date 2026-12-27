# Architecture

[Overview](#overview) · [One request](#one-request-step-by-step) · [Backend](#backend) ·
[Caching](#caching) · [Database](#database) · [Sessions](#sessions) · [Web app](#web-app) ·
[Decisions](#decisions) · [Known limits](#known-limits)

## Overview

The backend is one service with a public, versioned API. The web app is its first client and gets no
private shortcuts, so a mobile app can use the same API.

```mermaid
flowchart LR
    browser[Web app in the browser] --> web[Nginx]
    mobile[Future mobile app] -.-> web
    web -->|/api| api[FastAPI]
    api --> postgres[(PostgreSQL)]
    api --> redis[(Redis)]
    api -->|with the API key| openweather[OpenWeather]
```

PostgreSQL holds everything that must survive. Redis holds disposable copies, and the app works without
it. Only the backend knows the OpenWeather key.

## One request, step by step

`GET /api/v1/weather/current?city=Dublin`:

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Router
    participant S as Weather service
    participant R as Redis
    participant O as OpenWeather
    C->>A: city=Dublin
    A->>A: validate, count the request
    A->>S: Dublin, metric
    S->>R: where is Dublin?
    R-->>S: 53.3498, -6.2603
    S->>R: weather there, in metric units?
    alt fresh copy
        R-->>S: weather
    else nothing, or an old copy
        S->>O: ask for it
        O-->>S: their format
        S->>S: turn it into our own type
        S->>R: store it
    end
    S-->>A: weather
    A-->>C: 200 with data and meta
```

If OpenWeather fails and an old copy exists, the client gets that copy with `meta.stale` set to `true`.
Requests for the same thing at the same moment share one call.

## Backend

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

## Database

```mermaid
erDiagram
    users ||--o{ favourite_cities : saves
    users ||--o{ weather_search_history : makes
    users ||--o{ refresh_tokens : "is logged in with"
    users {
        uuid id PK
        text email UK "lowercase"
        text password_hash "Argon2id"
        timestamptz created_at
    }
    favourite_cities {
        uuid id PK "the city_id of the API"
        uuid user_id FK
        text name
        text state "or empty"
        text country_code
        numeric latitude "4 decimals"
        numeric longitude "4 decimals"
        timestamptz created_at
    }
    weather_search_history {
        uuid id PK
        uuid user_id FK
        text query "what was typed"
        text name
        text state "or empty"
        text country_code
        numeric latitude
        numeric longitude
        numeric temperature_celsius "or empty"
        text condition_code "or empty"
        timestamptz searched_at
    }
    refresh_tokens {
        uuid id PK
        uuid user_id FK
        uuid family_id "one login"
        bytea token_hash UK "SHA-256"
        timestamptz expires_at
        timestamptz replaced_at "or empty"
        timestamptz revoked_at "or empty"
        timestamptz created_at
    }
```

| Index | Serves |
| --- | --- |
| `users`: unique `email` | Login, and one account per address |
| `favourite_cities`: unique `(user_id, latitude, longitude)` | The list of one user, and no duplicates |
| `weather_search_history`: `(user_id, searched_at DESC, id DESC)` | Reading the history page by page |
| `refresh_tokens`: unique `token_hash`, plus `family_id` and `user_id` | Refreshing, and ending a session |

Coordinates are exact numbers and not floats, because the rule against duplicates compares them.
Deleting a user deletes everything that belongs to them.

## Sessions

Login starts a session with two tokens. The access token is short-lived and proves who is asking. The
refresh token gets the next one, and is replaced each time.

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as API
    participant P as PostgreSQL
    B->>A: POST /auth/login
    A->>P: store the hash of a refresh token
    A-->>B: access token, and the refresh token in a cookie
    Note over B: keeps the access token in memory only
    B->>A: GET /users/me with the access token
    A-->>B: 200
    Note over B,A: 15 minutes later
    B->>A: GET /users/me
    A-->>B: 401
    B->>A: POST /auth/refresh with the cookie
    A->>P: mark the old token as replaced, store a new one
    A-->>B: new tokens, and the request is repeated
```

If a replaced token is used again after 10 seconds, two parties hold it, so the whole session ends. The
[API guide](api.md#accounts) has the details.

## Web app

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

## Decisions

| Decision | Why | What it costs |
| --- | --- | --- |
| Layers in one service, not several services | Each file has one obvious home | One feature touches several folders |
| Interfaces only for the weather provider and the cache | Those are the parts that may be replaced | Tests of the rest need a real database |
| Our own weather format and condition codes | A change at OpenWeather stops in one file | A mapper to maintain |
| Free OpenWeather endpoints, not One Call | Nobody needs a payment card to run this | We group the three-hour steps into days ourselves |
| Clients send coordinates, `city` is a shortcut | Many cities share a name | Clients search first |
| `POST /history` instead of recording each `GET` | Refreshing a page is not a search | One more request |
| A random refresh token in PostgreSQL, not a second JWT | Logout and theft detection need something that can be revoked | A query for each refresh |
| One address for the web app and the API | The login cookie works, and no CORS is needed | A proxy in front of both |
| UUIDv7 as IDs | They sort by time and reveal no counts | 16 bytes instead of 8 |

The suggested project structure had `services/` and `types/` in the web app. They became `api/`, because
the client and its types are made from the same document.

## Known limits

- **No password reset and no email verification.** Both need an email service.
- **Registration reveals whether an email has an account.** Hiding it needs email verification too.
- **An access token outlives its logout**, by at most 15 minutes.
- **The search history grows without end.** Nothing deletes old entries yet.
- **Requests share a call within one process only.** Two API containers can ask OpenWeather the same
  thing at the same moment.
- **Search needs whole names.** OpenWeather does not find "Dubl".
