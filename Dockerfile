# Cloud Run-ready image: listens on $PORT, runs as a non-root user, no credentials inside.
ARG BASE=python:3.12-slim
FROM ${BASE}
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONUTF8=1 PORT=8080
WORKDIR /app
COPY requirements.txt .
# The optional "ca" secret is only for builds behind a TLS-inspecting proxy.
RUN --mount=type=secret,id=ca,required=false \
    if [ -f /run/secrets/ca ]; then export PIP_CERT=/run/secrets/ca; fi; \
    pip install --no-cache-dir -r requirements.txt
COPY cielo/ cielo/
COPY models/cloud.pkl models/cloud.pkl
COPY tools/scheduler.py tools/scheduler.py
RUN useradd --uid 10001 --no-create-home cielo
USER cielo
CMD exec gunicorn --bind 0.0.0.0:${PORT} --workers 1 --threads 4 --timeout 120 cielo.app:app
