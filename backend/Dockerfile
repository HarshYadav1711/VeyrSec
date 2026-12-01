# Build from the repository root: docker build -f backend/Dockerfile .   (the image needs ./scenarios too)
FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    VEYRSEC_DATABASE_URL=sqlite:////data/veyrsec.db
WORKDIR /app/backend
COPY backend/requirements.lock ./
RUN pip install --no-cache-dir -r requirements.lock
COPY backend/alembic.ini ./
COPY backend/app ./app
COPY backend/migrations ./migrations
COPY scenarios /app/scenarios
RUN useradd --system --uid 10001 veyr && mkdir /data && chown veyr /data
USER veyr
VOLUME /data
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=3s --start-period=20s CMD python -c "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/api/health/ready', timeout=2)"
# Single worker: the SQLite write lock and the in-process rate limiter assume one process (Architecture D5).
# Forwarded headers are not trusted by uvicorn (client-controlled); the app reads one configured header, see VEYRSEC_CLIENT_IP_HEADER.
# Access logs are off: the app writes its own privacy-conscious request log (route template, status, duration, request id).
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-proxy-headers", "--no-access-log"]
