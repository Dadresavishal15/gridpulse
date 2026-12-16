FROM apache/airflow:3.1.8-python3.11
USER root
RUN apt-get update && apt-get install -y --no-install-recommends openjdk-17-jre-headless git \
    && rm -rf /var/lib/apt/lists/* \
    && python -m venv /opt/gridpulse-venv \
    && chown -R airflow:0 /opt/gridpulse-venv
USER airflow
COPY --chown=airflow:0 requirements.txt pyproject.toml /tmp/gridpulse/
COPY --chown=airflow:0 src /tmp/gridpulse/src
RUN /opt/gridpulse-venv/bin/pip install --no-cache-dir -r /tmp/gridpulse/requirements.txt /tmp/gridpulse
