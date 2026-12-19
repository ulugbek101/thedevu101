# Образ приложения: один и тот же для режима разработки (DEBUG=1, SQLite, runserver)
# и продакшена (DEBUG=0, PostgreSQL, gunicorn) — режим выбирает docker/entrypoint.sh по .env
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# gettext нужен для makemessages/compilemessages внутри контейнера
RUN apt-get update \
    && apt-get install -y --no-install-recommends gettext \
    && apt-get clean \
    && find /var/lib/apt/lists -mindepth 1 -delete

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .
# Скрипт мог быть сохранён с CRLF на Windows: /bin/sh такие не запускает
RUN sed -i 's/\r$//' docker/entrypoint.sh && chmod +x docker/entrypoint.sh

EXPOSE 8000

ENTRYPOINT ["docker/entrypoint.sh"]
CMD ["serve"]
