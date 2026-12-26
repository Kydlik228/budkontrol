# 1. Збираємо фронтенд. Node.js потрібен лише тут, до готового образу він не потрапляє.
FROM node:24-slim AS frontend

WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# 2. Сервер і бот
FROM python:3.12-slim-bookworm

WORKDIR /app
ENV PYTHONUNBUFFERED=1 \
    PYTHONUTF8=1 \
    DATA_DIR=/app/data \
    DB_PATH=/app/data/budkontrol.db \
    SITE_DIR=/app/frontend/dist \
    WEB_HOST=0.0.0.0 \
    WEB_PORT=8080

COPY backend/pyproject.toml backend/poetry.lock ./backend/
RUN pip install --no-cache-dir "poetry==2.2.1" \
    && POETRY_VIRTUALENVS_CREATE=false poetry -P backend install --only main --no-interaction --no-ansi --no-cache
COPY run_all.py ./
COPY --from=frontend /frontend/dist/ ./frontend/dist/
COPY backend/ ./backend/
COPY telegram_bot/ ./telegram_bot/

RUN mkdir -p /app/data/backups /app/data/uploads

EXPOSE 8080
CMD ["python", "run_all.py"]
