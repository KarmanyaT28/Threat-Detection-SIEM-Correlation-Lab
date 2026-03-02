FROM python:3.11-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y --no-install-recommends     sqlite3 ca-certificates   && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml /app/
RUN pip install --no-cache-dir -U pip && pip install --no-cache-dir .

COPY src /app/src
COPY ../rules /app/rules
COPY ../config /app/config

VOLUME ["/data"]
CMD ["python", "-m", "src.main"]
