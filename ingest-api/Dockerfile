FROM python:3.11-slim

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y --no-install-recommends     curl ca-certificates   && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml /app/
RUN pip install --no-cache-dir -U pip && pip install --no-cache-dir .

COPY src /app/src
COPY ../config /app/config

EXPOSE 8080
CMD ["gunicorn", "-b", "0.0.0.0:8080", "src.app:create_app()"]
