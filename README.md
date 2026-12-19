# TaskFlow API

[![CI/CD](https://github.com/GrissaAbderrahmen/taskflow-api/actions/workflows/ci-cd.yml/badge.svg)](https://github.com/GrissaAbderrahmen/taskflow-api/actions/workflows/ci-cd.yml)
[![Image](https://img.shields.io/badge/image-ghcr.io%2Fgrissaabderrahmen%2Ftaskflow--api-blue?logo=docker)](https://github.com/GrissaAbderrahmen/taskflow-api/pkgs/container/taskflow-api)

A small task-manager REST API built with **FastAPI**, used to practice DevOps end to end:
GitHub workflow, CI/CD, Docker, Kubernetes, observability (metrics, logs, traces) and
security scanning (SAST and DAST).

**Author:** Grissa Abderrahmen, class GRP D. DevOps course project.

- **API logic:** [`app/main.py`](app/main.py), 119 lines, under the 150-line budget
- **Observability wiring:** [`app/observability.py`](app/observability.py)
- **Final report:** [`docs/REPORT.md`](docs/REPORT.md)

## Contents

- [Architecture](#architecture)
- [Tech stack](#tech-stack)
- [Project structure](#project-structure)
- [Run locally](#run-locally)
- [API reference and examples](#api-reference-and-examples)
- [Docker](#docker)
- [Kubernetes](#kubernetes)
- [Observability](#observability)
- [Security](#security)
- [CI/CD pipeline](#cicd-pipeline)
- [Configuration](#configuration)
- [Development workflow](#development-workflow)

## Architecture

![Architecture: CI/CD pipeline and runtime](docs/architecture.svg)

The same four services run in **docker-compose** and in **Kubernetes**, with the same configuration
files from [`observability/`](observability/).

## Tech stack

| Area | Tools |
|---|---|
| API | Python 3.13, FastAPI, Pydantic, Uvicorn |
| Tests and lint | pytest, pytest-cov (fails under 90 %), ruff |
| Containers | Docker (multi-stage, non-root), docker-compose |
| Registry | GitHub Container Registry (`ghcr.io`), Docker Hub optional |
| Orchestration | Kubernetes on kind, kustomize |
| Metrics | prometheus-client, Prometheus, Grafana |
| Logs | Structured JSON logs on stdout |
| Tracing | OpenTelemetry SDK + FastAPI instrumentation, OTLP, Jaeger |
| SAST | Bandit, Semgrep, pip-audit, GitHub code scanning |
| DAST | OWASP ZAP API scan |
| CI/CD | GitHub Actions |

## Project structure

```text
.
├── app/
│   ├── main.py               # REST API: models, in-memory store, endpoints
│   └── observability.py      # metrics, JSON logs, tracing, /metrics
├── tests/                    # pytest suites: API, observability, security headers
├── observability/            # Prometheus + Grafana config shared by compose and Kubernetes
│   ├── prometheus/prometheus.yml
│   ├── grafana/              # provisioned data sources and the TaskFlow dashboard
│   └── kustomization.yaml    # turns those files into ConfigMaps
├── k8s/                      # namespace, API, Prometheus, Grafana, Jaeger manifests
├── scripts/
│   ├── kind-deploy.sh        # deploy to kind (used locally and by CI)
│   ├── sarif_gate.py         # SAST summary + gate
│   └── zap_gate.py           # DAST summary + gate
├── docs/
│   ├── REPORT.md             # final report
│   ├── EVIDENCE.md           # screenshots, logs, scan results
│   └── evidence/             # raw evidence files and CI reports
├── .github/workflows/ci-cd.yml
├── Dockerfile
└── docker-compose.yml
```

## Run locally

Requirements: Python 3.12 or newer.

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload
```

- API: <http://localhost:8000>
- Interactive docs (Swagger UI): <http://localhost:8000/docs>
- OpenAPI spec: <http://localhost:8000/openapi.json>

Run the checks that CI runs:

```bash
ruff check .
ruff format --check .
pytest --cov=app
```

## API reference and examples

| Method | Path | Description | Success |
|---|---|---|---|
| GET | `/health` | Liveness and readiness check | 200 |
| GET | `/tasks` | List tasks, `?done=true\|false` to filter | 200 |
| POST | `/tasks` | Create a task | 201 |
| GET | `/tasks/{id}` | Get one task | 200 |
| PATCH | `/tasks/{id}` | Update some fields of a task | 200 |
| DELETE | `/tasks/{id}` | Delete a task | 204 |
| GET | `/metrics` | Prometheus metrics | 200 |

A task looks like this:

```json
{"id": 1, "title": "Write the Dockerfile", "description": "", "done": false,
 "created_at": "2026-12-18T18:23:25.209068Z"}
```

Errors: `404` for an unknown id, `422` for an invalid body (empty title, title over 200
characters, wrong types), `500` with a generic message for unexpected errors.

```bash
# Create
curl -X POST localhost:8000/tasks -H "Content-Type: application/json" \
     -d '{"title": "Write the Dockerfile", "description": "multi-stage, non-root"}'

# List, and list only finished tasks
curl localhost:8000/tasks
curl "localhost:8000/tasks?done=true"

# Read, update, delete
curl localhost:8000/tasks/1
curl -X PATCH localhost:8000/tasks/1 -H "Content-Type: application/json" -d '{"done": true}'
curl -X DELETE localhost:8000/tasks/1

# Every traced response carries its trace id
curl -i localhost:8000/tasks | grep -i x-trace-id
```

> Tasks are stored in memory: they reset when the API restarts, and each running copy of
> the API has its own data. That is why Kubernetes runs a single replica.

## Docker

### Use the published image

```bash
docker run -p 8000:8000 ghcr.io/grissaabderrahmen/taskflow-api:latest
```

Tags: `latest` (last build of `main`) and `sha-<short commit>` for every build.

### Build it yourself

```bash
docker build -t taskflow-api:local .
docker run -p 8000:8000 taskflow-api:local
```

The image is multi-stage (build tools stay out of the final image), runs as the unprivileged
user `10001`, and has a `HEALTHCHECK` on `/health`.

### Run the whole stack with docker-compose

```bash
docker compose up -d --build --wait
```

| Service | URL |
|---|---|
| TaskFlow API | <http://localhost:8000/docs> |
| Grafana (TaskFlow dashboard) | <http://localhost:3000> (anonymous view, admin / `admin` to edit) |
| Prometheus | <http://localhost:9090> |
| Jaeger | <http://localhost:16686> |

```bash
docker compose logs -f taskflow-api   # JSON logs
docker compose down                   # stop everything
```

## Kubernetes

Everything runs in the `taskflow` namespace: the API plus Prometheus, Grafana and Jaeger.
The manifests are in [`k8s/`](k8s/) and are built with kustomize.

| Manifest | Contents |
|---|---|
| `k8s/namespace.yaml` | `taskflow` namespace |
| `k8s/api.yaml` | ConfigMap (env vars), Deployment, Service for the API |
| `k8s/monitoring.yaml` | Deployments and Services for Prometheus, Grafana, Jaeger |
| `observability/kustomization.yaml` | ConfigMaps generated from the shared config files |
| `k8s/kustomization.yaml` | Ties it together, sets the namespace and the image |

The API Deployment has readiness and liveness probes on `/health`, CPU and memory requests
and limits, and runs non-root with a read-only root filesystem, no Linux capabilities and the
default seccomp profile. It uses the `Recreate` strategy: tasks live in memory, so a rolling
update would briefly run two pods holding different data. Each deploy starts with an empty store.

### Deploy to kind

Requirements: Docker, [kind](https://kind.sigs.k8s.io/) and kubectl. On Windows, run the
script from Git Bash.

```bash
scripts/kind-deploy.sh                      # deploys the published image from GHCR
# or, to deploy an image you just built:
docker build -t taskflow-api:local . && scripts/kind-deploy.sh taskflow-api:local
```

The script creates the `taskflow` cluster if needed, applies the manifests and waits until
every Deployment is available. CI runs the same script.

```bash
kubectl -n taskflow get pods,services

kubectl -n taskflow port-forward svc/taskflow-api 8000:8000
kubectl -n taskflow port-forward svc/grafana 3000:3000
kubectl -n taskflow port-forward svc/prometheus 9090:9090
kubectl -n taskflow port-forward svc/jaeger 16686:16686

kubectl -n taskflow logs -f deployment/taskflow-api   # JSON logs
kind delete cluster --name taskflow                     # clean up
```

### Use minikube instead

```bash
minikube start
kubectl apply -k k8s
kubectl -n taskflow wait --for=condition=Available deployment --all --timeout=300s
```

## Observability

| Pillar | Where | How |
|---|---|---|
| Metrics | `GET /metrics`, Prometheus, Grafana dashboard **TaskFlow API** | prometheus-client |
| Logs | stdout (`docker compose logs`, `kubectl logs`) | JSON formatter on Python logging |
| Traces | Jaeger UI, Grafana Explore (Jaeger data source) | OpenTelemetry, OTLP/HTTP |

### Metrics

| Metric | Type | Labels |
|---|---|---|
| `http_requests_total` | counter | `method`, `route`, `status` |
| `http_request_duration_seconds` | histogram | `method`, `route` |
| `taskflow_tasks` | gauge | number of stored tasks |

Labels use the route template (`/tasks/{task_id}`), not the raw path, so the number of time
series stays bounded. Latency buckets start at 1 ms because the API answers in 1 to 3 ms; the
Prometheus defaults start at 5 ms and hid the real percentiles (#23). The Grafana dashboard shows the request rate, 5xx ratio, p50/p95/p99
latency per route, stored tasks and responses by status class.

### Logs

One JSON object per line, including one line per request:

```json
{"time": "2026-12-18T18:41:24+0000", "level": "INFO", "logger": "taskflow", "message": "request",
 "method": "GET", "path": "/tasks/1", "route": "/tasks/{task_id}", "status": 200,
 "duration_ms": 1.31, "client": "172.24.0.1", "trace_id": "3764644640ad7cb3e0b39cb542424b49"}
```

Unhandled errors are logged at `ERROR` with the stack trace, and the client only gets
`{"detail": "Internal Server Error"}`.

### Traces

Each request gets a span named after its route (for example `PATCH /tasks/{task_id}`). The
`X-Trace-Id` response header and the `trace_id` log field hold the same id, so you can go from
a log line or a client report straight to the trace in Jaeger. `/health` and `/metrics` are
not traced.

## Security

### SAST (every push and pull request)

| Tool | Scope |
|---|---|
| Bandit | Python code in `app/` |
| Semgrep | Rulesets for Python, OWASP Top 10, Dockerfile, Kubernetes and GitHub Actions |
| pip-audit | Pinned dependencies against known CVEs |

Results go to the repository's **Security → Code scanning** tab and to the `sast-reports`
workflow artifact (`bandit.sarif`, `semgrep.sarif`, `pip-audit.json`). Any error-level finding
or known vulnerability fails the pipeline. The first Semgrep run flagged GitHub Actions pinned
to mutable tags and a writable Grafana filesystem; both were fixed (#20, #21).

### DAST (every push and pull request)

OWASP ZAP runs an API scan against the API **deployed on Kubernetes**, driven by its OpenAPI
spec. The HTML, JSON and Markdown reports are in the `dast-report` artifact, and a high-risk
alert fails the pipeline.

| Scan | High | Medium | Low | Informational |
|---|---|---|---|---|
| First scan | 0 | 0 | 2 (missing `X-Content-Type-Options`, `Cross-Origin-Resource-Policy`) | 3 |
| After the fix in #22 | 0 | 0 | 0 | 2 (expected: 4xx answers to attack probes, `no-store` content) |

### Hardening

- Non-root container user, read-only root filesystem, no Linux capabilities, seccomp
  `RuntimeDefault`, no service-account token
- Security headers on every response (`X-Content-Type-Options`, `X-Frame-Options`,
  `Cache-Control`, `Content-Security-Policy` on API responses); no `Server` header
- Input validation with Pydantic (length limits, types); generic error bodies
- Pinned dependencies and container images; GitHub Actions pinned to commit SHAs
- Least-privilege `permissions` for every CI job

## CI/CD pipeline

[`.github/workflows/ci-cd.yml`](.github/workflows/ci-cd.yml) runs on every pull request, on
every push to `main` and on demand.

```mermaid
flowchart LR
    test[Lint and test] --> build[Build and smoke-test image]
    sast[SAST<br/>Bandit, Semgrep, pip-audit] --> build
    build --> deploy[Deploy to kind<br/>+ DAST with OWASP ZAP]
    deploy --> publish[Publish image to GHCR<br/>main only]
```

| Job | What it does | Artifacts |
|---|---|---|
| Lint and test | ruff, pytest with coverage | `test-reports` |
| SAST | Bandit, Semgrep, pip-audit, SARIF upload | `sast-reports` |
| Build and smoke-test image | Build, non-root check, run, health, JSON-log and trace-header checks | `image` |
| Deploy to Kubernetes (kind) and DAST | Same deploy script as local, smoke tests, Prometheus/Jaeger/Grafana checks, ZAP scan | `deployment-evidence`, `dast-report` |
| Publish image | Pushes the tested image to `ghcr.io` (and Docker Hub when its secrets exist) | - |

The image that is published is the exact artifact that was tested, deployed and scanned.

To also publish to Docker Hub, add the repository secrets `DOCKERHUB_USERNAME` and
`DOCKERHUB_TOKEN` (a Docker Hub access token).

## Configuration

| Variable | Default | Purpose |
|---|---|---|
| `LOG_LEVEL` | `INFO` | Log level |
| `OTEL_SERVICE_NAME` | `taskflow-api` | Service name on spans |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | unset | OTLP/HTTP endpoint, for example `http://jaeger:4318`. Unset: spans are not exported |
| `GRAFANA_ADMIN_PASSWORD` | `admin` | Grafana admin password in docker-compose |

## Development workflow

- Every piece of work starts as a [GitHub issue](https://github.com/GrissaAbderrahmen/taskflow-api/issues?q=is%3Aissue).
- Each issue gets its own branch and pull request, which closes the issue when merged.
- `main` is protected: pull requests need a green CI run before they are merged (squash merge).
