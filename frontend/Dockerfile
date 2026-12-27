# syntax=docker/dockerfile:1

# Stage 1 builds the web app. Node.js and all packages stay behind here.
FROM node:26-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci --no-fund --no-audit
COPY . .
# Without the type check of `npm run build`: that is the pipeline's job, and it needs the tests too.
RUN npx vite build

# Stage 2 is Nginx and the finished files. This variant of the official image never runs as root.
FROM nginxinc/nginx-unprivileged:1.30-alpine-slim
# At startup the image fills these in and writes the result to /etc/nginx/conf.d.
#   API_ADDRESS    where the backend answers
#   TRUSTED_PROXY  address or network of a proxy in front of this one. Nobody by default.
#   PORT           the port to listen on
ENV API_ADDRESS=api:8000 TRUSTED_PROXY=127.0.0.1 PORT=8080 NGINX_ENTRYPOINT_LOCAL_RESOLVERS=1
COPY nginx/default.conf.template /etc/nginx/templates/
COPY nginx/web-headers.conf /etc/nginx/
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --start-interval=1s \
  CMD wget -q -O /dev/null "http://127.0.0.1:$PORT/healthz"
