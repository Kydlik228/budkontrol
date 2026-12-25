FROM node:24-bookworm-slim AS node
FROM python:3.12-slim-bookworm
COPY --from=node /usr/local/bin/node /usr/local/bin/node
RUN apt-get update && apt-get install -y --no-install-recommends libstdc++6 libatomic1 && rm -rf /var/lib/apt/lists/* && node --version

WORKDIR /app
ENV PYTHONUNBUFFERED=1 \
    PYTHONUTF8=1 \
    DATA_DIR=/app/data \
    DB_PATH=/app/data/budkontrol.db \
    SITE_DIR=/app/frontend \
    WEB_HOST=0.0.0.0 \
    WEB_PORT=8080

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY run_all.py ./
COPY frontend/ ./frontend/
COPY backend/ ./backend/
COPY telegram_bot/ ./telegram_bot/

RUN mkdir -p /app/data/backups /app/data/uploads

EXPOSE 8080
CMD ["python", "run_all.py"]
