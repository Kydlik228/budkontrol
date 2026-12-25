FROM node:24-bookworm-slim AS node
FROM python:3.12-slim-bookworm
COPY --from=node /usr/local/bin/node /usr/local/bin/node
RUN apt-get update && apt-get install -y --no-install-recommends libstdc++6 libatomic1 && rm -rf /var/lib/apt/lists/* && node --version

WORKDIR /app
ENV PYTHONUNBUFFERED=1 \
    PYTHONUTF8=1 \
    DATA_DIR=/app/data \
    DB_PATH=/app/data/budkontrol.db \
    SITE_DIR=/app/site \
    WEBAPP_DIR=/app/webapp \
    WEB_HOST=0.0.0.0 \
    WEB_PORT=8080

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY bot.py api_server.py run_all.py storage.py schema.sql v23.py rules.mjs ./
COPY site ./site
COPY webapp ./webapp

RUN mkdir -p /app/data/backups /app/data/uploads

EXPOSE 8080
CMD ["python", "run_all.py"]
