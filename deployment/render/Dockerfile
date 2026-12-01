# Render free web service: FastAPI (private, 127.0.0.1:8000) + Next.js (public, $PORT) in ONE container. Build from the repo root:
#   docker build -f deployment/render/Dockerfile .
FROM node:24-slim AS web
WORKDIR /app
ENV NEXT_TELEMETRY_DISABLED=1 API_INTERNAL_URL=http://127.0.0.1:8000
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ .
RUN npm run build

FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 API_INTERNAL_URL=http://127.0.0.1:8000
WORKDIR /app/backend
COPY backend/requirements.lock ./
RUN pip install --no-cache-dir -r requirements.lock
COPY backend/alembic.ini ./
COPY backend/app ./app
COPY backend/migrations ./migrations
COPY scenarios /app/scenarios
COPY --from=web /usr/local/bin/node /usr/local/bin/node
COPY --from=web /app/.next/standalone /app/web
COPY --from=web /app/.next/static /app/web/.next/static
COPY deployment/render/supervise.py /app/supervise.py
RUN useradd --system --uid 10001 veyr && chown -R veyr /app
USER veyr
# No VEYRSEC_DATABASE_URL here: it is injected by the platform (secret), never baked into the image.
CMD ["python", "/app/supervise.py"]
