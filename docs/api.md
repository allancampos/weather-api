# API

All paths start with `/api/v1`. The complete reference, with every field, is made from the code: open
<http://localhost:8080/api/v1/docs> while the app runs, or `/api/v1/docs` at any other address of the
backend. Other tools can read the same as `/api/v1/openapi.json`.

[Weather](#weather) · [Accounts](#accounts) · [Favourites and history](#favourites-and-history) ·
[Health](#health) · [Using the API from another app](#using-the-api-from-another-app)

## Responses

A successful response has the result in `data`, and facts about it in `meta`. For example,
`GET /weather/current?city=Dublin`:

```json
{
  "data": {
    "location": {
      "name": "Dublin",
      "state": "Leinster",
      "country_code": "IE",
      "latitude": 53.3498,
      "longitude": -6.2603,
      "utc_offset_seconds": 0
    },
    "observed_at": "2026-12-27T18:31:57Z",
    "condition": { "code": "rain", "description": "light rain", "icon": "rain-night" },
    "temperature": 3.33,
    "feels_like": 1.33,
    "humidity_percent": 87,
    "pressure_hpa": 1009,
    "visibility_m": 10000,
    "wind": { "speed": 5.1, "gust": 9.3, "direction_degrees": 230 },
    "sunrise": "2026-12-27T08:00:00Z",
    "sunset": "2026-12-27T17:00:00Z"
  },
  "meta": {
    "request_id": "01a2b8c6-10e5-72c8-b878-2e62617373ed",
    "units": "metric",
    "fetched_at": "2026-12-27T18:31:57.937833Z",
    "stale": false
  }
}
```

An error is `application/problem+json`, following [RFC 9457](https://www.rfc-editor.org/rfc/rfc9457).
Clients should branch on `code`, because the texts can change:

```json
{
  "type": "about:blank",
  "title": "City not found",
  "status": 404,
  "detail": "No place matches 'Atlantis'.",
  "code": "city_not_found",
  "request_id": "01a2b8c6-10ff-7400-9599-5d8868cb2081"
}
```

- **`request_id`** is also in the `X-Request-ID` header and on every log line of that request.
- **`errors`** is added to a 422, and names each value that is missing or invalid.
- **400 `bad_request`** is possible for any endpoint that reads a body, when the body cannot be read as
  text.
- **Times** are in UTC. Add `utc_offset_seconds` to get the city's own time.

## Weather

All paths start with `/api/v1/weather`. No login is needed.

| Endpoint | Returns |
| --- | --- |
| `GET /search?city=Dublin` | Up to five matching places |
| `GET /current?city=Dublin` | The weather now |
| `GET /forecast?city=Dublin` | Five days, each with a summary and three-hour steps |

`current` and `forecast` also accept `lat` and `lon` instead of `city`, which is how to choose between
cities that share a name. Add `units=imperial` for Fahrenheit and miles per hour.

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

These endpoints are the only ones that handle passwords and refresh tokens.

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

## Health

`GET /health` returns 200 with `status` set to `ok`, or to `degraded` when Redis is down and everything
still works, only slower. It returns 503 when PostgreSQL cannot be reached.

## Using the API from another app

The web app has no private access: it uses exactly what is described here. A mobile app can do the same.

1. Log in with `X-Client-Type: native`, and keep the refresh token in the secure storage of the phone.
2. Send the access token as `Authorization: Bearer …` with each protected request.
3. After a 401, call `/auth/refresh` once, store both new tokens, and repeat the request.

```bash
API=http://localhost:8080/api/v1
JSON='Content-Type: application/json'
ACCOUNT='{"email": "ada@example.com", "password": "correct horse battery"}'

curl -X POST $API/auth/register -H "$JSON" -d "$ACCOUNT"
curl -X POST $API/auth/login -H "$JSON" -H 'X-Client-Type: native' -d "$ACCOUNT"
curl $API/users/me -H "Authorization: Bearer <access_token>"
```

Clients in TypeScript, Swift, Kotlin or Dart can generate their types from `/api/v1/openapi.json`. The
web app does this with `openapi-typescript`.
