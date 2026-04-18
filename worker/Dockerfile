FROM python:3.11-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PYTHONPATH=/app/backend:/app/worker

RUN apt-get update \
  && apt-get install -y --no-install-recommends build-essential gcc libpq-dev \
  && rm -rf /var/lib/apt/lists/*

COPY backend /app/backend
COPY worker /app/worker
RUN pip install --upgrade pip && pip install -e /app/backend

CMD ["python", "/app/worker/worker.py"]
