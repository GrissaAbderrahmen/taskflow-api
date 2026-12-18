# syntax=docker/dockerfile:1

# ---- Build stage: install the dependencies into a virtual environment ----
FROM python:3.13-slim AS build
ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"
COPY requirements.txt .
RUN pip install -r requirements.txt

# ---- Runtime stage: only the virtual environment and the app code ----
FROM python:3.13-slim AS runtime
LABEL org.opencontainers.image.title="taskflow-api" \
      org.opencontainers.image.description="TaskFlow API: a small task-manager REST API" \
      org.opencontainers.image.source="https://github.com/GrissaAbderrahmen/taskflow-api"
ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
RUN useradd --system --uid 10001 --no-create-home app
WORKDIR /app
COPY --from=build /opt/venv /opt/venv
COPY app ./app

# Run as an unprivileged user (numeric so Kubernetes can verify runAsNonRoot).
USER 10001
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=3s --start-period=10s --retries=3 \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"]
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-server-header"]
