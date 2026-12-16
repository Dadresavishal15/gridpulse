FROM python:3.11.14-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends openjdk-17-jre-headless git \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /opt/gridpulse
COPY requirements.txt pyproject.toml ./
COPY src ./src
RUN pip install --no-cache-dir -r requirements.txt .
ENV PYTHONUNBUFFERED=1 HOME=/tmp
