FROM node:22-bookworm-slim@sha256:bb1bfa8eeb0ecbb463fc52f1b689d147b73f53cc57ab6cf0d22eb27504e27070 AS frontend
WORKDIR /ui
COPY frontend/package*.json ./
RUN npm ci --legacy-peer-deps --no-audit --no-fund
COPY frontend/ ./
RUN npm run check && npm run build

FROM python:3.11-slim-bookworm@sha256:ef56ae98435cc40d8a27020b0b32a9941515acd5840f0fba34858bb34dd362d1
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 APP_ENV=production
COPY requirements.txt constraints.txt ./
RUN pip install --no-cache-dir -c constraints.txt -r requirements.txt && pip check && useradd --uid 10001 --create-home portal && mkdir -p instance/uploads && chown -R portal:portal instance
COPY app.py config.py delivery.py migrate.py models.py responses.py security.py validation.py LICENSE ./
COPY routes/ routes/
COPY services/ services/
COPY migrations/ migrations/
COPY templates/ templates/
COPY static/ static/
COPY --from=frontend /ui/dist frontend/dist/
RUN chmod -R a+rX *.py LICENSE routes services templates static migrations frontend
USER portal
EXPOSE 8080
HEALTHCHECK --interval=15s --timeout=4s --start-period=10s --retries=4 CMD ["python","-c","from urllib.request import urlopen; urlopen('http://127.0.0.1:8080/healthz', timeout=3)"]
CMD ["gunicorn","--bind=0.0.0.0:8080","--workers=2","--timeout=60","app:create_app('production')"]
