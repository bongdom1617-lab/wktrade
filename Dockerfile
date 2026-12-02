FROM python:3.12-slim-bookworm AS python-deps
WORKDIR /build
COPY backend/requirements.txt ./
RUN python -m venv /opt/wktrade-venv \
    && /opt/wktrade-venv/bin/pip install --no-cache-dir -r requirements.txt

FROM node:22-bookworm-slim AS web-build
WORKDIR /app
ENV NEXT_TELEMETRY_DISABLED=1
COPY package*.json ./
RUN npm ci --no-audit --no-fund
COPY next.config.ts next-env.d.ts postcss.config.mjs tsconfig.json ./
COPY src ./src
RUN npm run build

FROM python:3.12-slim-bookworm AS runtime
RUN apt-get update && apt-get install -y --no-install-recommends libstdc++6 && rm -rf /var/lib/apt/lists/*
COPY --from=web-build /usr/local/bin/node /usr/local/bin/node
COPY --from=python-deps /opt/wktrade-venv /opt/wktrade-venv
WORKDIR /app
ENV NEXT_TELEMETRY_DISABLED=1 PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 GATEWAY_HOST=0.0.0.0
COPY --from=web-build /app/.next/standalone ./standalone
COPY --from=web-build /app/.next/static ./standalone/.next/static
COPY backend/app ./backend/app
COPY gateway/server.mjs ./gateway/server.mjs
COPY deploy/start-hosted.sh ./deploy/start-hosted.sh
RUN chown -R 1000:1000 /app/backend
USER 1000:1000
EXPOSE 10000
CMD ["/bin/bash", "deploy/start-hosted.sh"]
