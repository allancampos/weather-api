# syntax=docker/dockerfile:1

# Stage 1 installs the packages. uv and its cache stay behind here.
FROM python:3.14-slim AS build
COPY --from=astral/uv:0.11 /uv /bin/uv
# Compile now, because the finished container cannot write. Use the image's Python, not a download.
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /srv
# Only these two files, so a change in our code does not install every package again.
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-dev

# Stage 2 is what runs.
FROM python:3.14-slim
ENV PATH=/srv/.venv/bin:$PATH PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /srv
COPY --from=build /srv/.venv .venv
COPY pyproject.toml ./
COPY alembic alembic
COPY app app
RUN python -m compileall -q app alembic

# A number, because Kubernetes cannot tell from a name whether a user is root.
USER 10001:10001
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --start-interval=1s \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health', timeout=4)"]
# A list and not a line of text: without a shell in between, `docker stop` reaches Uvicorn, which
# finishes the open requests first. One process: start more containers to handle more requests.
CMD ["uvicorn", "--factory", "app.main:create_app", "--host", "0.0.0.0", "--port", "8000", \
     "--no-server-header", "--timeout-graceful-shutdown", "8"]
