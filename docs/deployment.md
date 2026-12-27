# Put it online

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
- **The images are public**, so the server needs no GitHub account. If you make them private, run
  `docker login ghcr.io` first.
- **Back up** the database yourself, for example with `pg_dump`.
- **On a managed platform**, run both images there with the [settings](../README.md#settings), and run
  `alembic upgrade head` in the `api` image before each release. The web app and the API must share one
  address.

## Before you open it to everyone

- [ ] `JWT_SECRET` and `POSTGRES_PASSWORD` are new, and used nowhere else.
- [ ] Only ports 80 and 443 are open. Compose keeps all others on the server itself.
- [ ] `https://<your domain>/api/v1/health` says `ok` for the database and Redis.
- [ ] After logging in, reloading the page keeps you logged in. If not, HTTPS or the `Host` header is
      wrong.
- [ ] A backup of the database exists, and you have restored it once to try.

## Behind a proxy

The backend counts requests per visitor, so it has to know who the visitor is. Each proxy must replace
`X-Forwarded-For` with the address it sees, and each server must trust only the proxy in front of it.

For the backend, that is `FORWARDED_ALLOW_IPS`, a setting of Uvicorn: the address of the proxy. Without it, all visitors share one limit. With `*`, anyone who reaches the backend directly
can invent an address.

Compose sets this up already. On another platform, set `FORWARDED_ALLOW_IPS` for the `api` image and
`TRUSTED_PROXY` for the `web` image.
