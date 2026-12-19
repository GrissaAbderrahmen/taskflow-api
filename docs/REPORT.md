# TaskFlow API: DevOps Project Report

**Author:** Grissa Abderrahmen · **Class:** GRP D ·
**Repository:** [github.com/GrissaAbderrahmen/taskflow-api](https://github.com/GrissaAbderrahmen/taskflow-api) ·
**Image:** `ghcr.io/grissaabderrahmen/taskflow-api` ·
**Evidence:** [EVIDENCE.md](EVIDENCE.md)

## 1. Architecture

TaskFlow is a small REST API for managing tasks (create, list and filter, read, update, delete),
written with FastAPI. The API logic is 119 lines (`app/main.py`); metrics, logs and tracing are
in `app/observability.py`. Tasks are kept in memory, so the service runs as a single replica.
The same four services (API, Prometheus, Grafana, Jaeger) run in docker-compose and in a
Kubernetes namespace, built from the same configuration files.

![Architecture](architecture.svg)

## 2. Tools

| Area | Tools | Why |
|---|---|---|
| API and tests | Python 3.13, FastAPI, Pydantic, pytest, ruff | Validation and an OpenAPI spec with little code; 30 tests, 99 % coverage (gate: 90 %) |
| Containers | Docker (multi-stage, non-root), docker-compose | Small image; the whole stack starts with one command |
| Registry | GitHub Container Registry | Uses the built-in `GITHUB_TOKEN`; Docker Hub is optional through secrets |
| Orchestration | kind, kustomize | Real Kubernetes locally and in CI; one config shared with compose |
| Observability | prometheus-client, Prometheus, Grafana, OpenTelemetry, Jaeger | Open standards (PromQL, OTLP), so the backends can be swapped |
| Security | Bandit, Semgrep, pip-audit, OWASP ZAP | Covers the code, the configuration, the dependencies and the running service |

## 3. CI/CD pipeline

One GitHub Actions workflow runs on every pull request and every push to `main`.
**Lint and test** and **SAST** run in parallel; the image is built only if both pass. It is then
smoke-tested (non-root user, health check, JSON logs, trace and security headers) and saved as an
artifact. The **deploy** job creates a fresh kind cluster, deploys that artifact with the same
script developers use, checks the API through its Service, checks that Prometheus scrapes it, that
traces reach Jaeger and that Grafana serves the dashboard, and then runs the **DAST** scan. Only on
`main`, the exact image that passed all of this is **published** to GHCR as `latest` and
`sha-<commit>`: it is promoted, never rebuilt. Actions are pinned to commit SHAs and every job has
least-privilege permissions. `main` is protected: every task went through its own
GitHub issue and pull request, merged only after a green pipeline. A peer review exchange with
Mahmoud Amri found six issues in this project; all were fixed in #30.

## 4. Observability

- **Metrics:** `/metrics` exposes `http_requests_total{method, route, status}`, the
  `http_request_duration_seconds` histogram and the `taskflow_tasks` gauge. Labels use route
  templates (`/tasks/{task_id}`) so cardinality stays bounded. The provisioned Grafana dashboard
  shows request rate, 5xx ratio, p50/p95/p99 latency by route, stored tasks and status classes.
  Under demo traffic: 8.4 req/s, 0 % server errors, p50 ≈ 2 ms, p95 ≈ 4.4 ms.
- **Logs:** one JSON object per line, with `method`, `path`, `route`, `status`, `duration_ms`,
  `client` and `trace_id`. Unhandled errors are logged with their stack trace while the client
  only gets a generic 500.
- **Tracing:** an OpenTelemetry span per request, exported over OTLP to Jaeger. The `X-Trace-Id`
  response header equals the `trace_id` in the log line, so a log entry or a user report leads
  straight to its trace.

![Grafana dashboard under demo traffic](evidence/grafana-dashboard.png)

## 5. Security

- **SAST:** Bandit (Python), Semgrep (Python, OWASP Top 10, Dockerfile, Kubernetes and GitHub
  Actions rules) and pip-audit (39 dependencies), with results in GitHub code scanning. The first
  run found 10 GitHub Actions pinned to mutable tags and a writable Grafana root filesystem; both
  were fixed. Current result: 0 findings, 0 known vulnerabilities.
- **DAST:** an OWASP ZAP API scan of the API deployed in kind, driven by its OpenAPI spec. The first
  scan reported 2 Low alerts (missing `X-Content-Type-Options` and `Cross-Origin-Resource-Policy`)
  and 3 informational ones. After adding security headers and removing the `Server` header:
  0 High, 0 Medium, 0 Low, and 2 expected informational alerts.
- **Hardening:** non-root UID 10001, read-only root filesystem, all Linux capabilities dropped,
  seccomp `RuntimeDefault`, no service-account token, pinned images and dependencies.

## 6. Kubernetes setup

kustomize builds the `taskflow` namespace: the API ConfigMap, Deployment and Service, plus
Prometheus, Grafana and Jaeger, whose ConfigMaps are generated from the files docker-compose uses.
The API has readiness and liveness probes on `/health`, CPU and memory requests and limits, and the
`Recreate` update strategy: with tasks in memory, a rolling update would briefly run two pods
holding different data (found in peer review). `scripts/kind-deploy.sh` deploys locally (kind v0.33, Kubernetes v1.37) and in CI.

## 7. Lessons learned

1. **Scan the pipeline too.** Semgrep's first findings were in the CI workflow, not in the app.
2. **DAST finds what unit tests miss.** The missing headers only showed when the running service was attacked.
3. **Metrics can mislead quietly.** Default buckets (≥ 5 ms) made p95 a flat 4.8 ms; the dashboard revealed it and #23 fixed it.
4. **Isolate tools.** Installing Semgrep next to the app downgraded OpenTelemetry packages; scanners now run in their own job.
5. **Promote, don't rebuild.** The image that was tested, deployed and scanned is the one that ships.
6. **Local friction is real.** Slow pulls into kind and an image-store incompatibility (`kind load` failed; `docker save --platform` plus `kind load image-archive` worked), and CRLF line endings on Windows (fixed with `.gitattributes`).
7. **Peer review sees what the author doesn't.** A classmate found a race in the store, no size cap, and a rolling update that split the in-memory data.
8. **State drives architecture.** In-memory data forces one replica. Next steps: a database to scale out, an Ingress with TLS, alerting rules, log aggregation (Loki) and a cloud cluster.
