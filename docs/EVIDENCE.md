# Evidence

Proof for each deliverable of the project brief. Raw files are in [`evidence/`](evidence/);
the CI reports in [`evidence/ci/`](evidence/ci/) come from the
[pipeline run on `main`](https://github.com/GrissaAbderrahmen/taskflow-api/actions/runs/50370964874).

## CI/CD pipeline

Every pull request and every push to `main` runs the
[CI/CD workflow](https://github.com/GrissaAbderrahmen/taskflow-api/actions/workflows/ci-cd.yml):

| Job | Result on `main` |
|---|---|
| Lint and test | 26 tests passed, 99 % coverage (30 on `main` today) ([JUnit](evidence/ci/test-reports/reports/junit.xml), [coverage](evidence/ci/test-reports/coverage.xml)) |
| SAST (Bandit, Semgrep, pip-audit) | 0 findings ([Bandit](evidence/ci/sast-reports/bandit.sarif), [Semgrep](evidence/ci/sast-reports/semgrep.sarif)) |
| Build and smoke-test image | Passed |
| Deploy to Kubernetes (kind) and DAST | Passed ([deployment evidence](evidence/ci/deployment-evidence/), [ZAP report](evidence/ci/dast-report/zap-report.md)) |
| Publish image | `ghcr.io/grissaabderrahmen/taskflow-api:latest` and `:sha-<commit>` |

## Published image

```bash
docker pull ghcr.io/grissaabderrahmen/taskflow-api:latest
```

Package page: <https://github.com/GrissaAbderrahmen/taskflow-api/pkgs/container/taskflow-api>

## Observability

### Metrics endpoint

Excerpt of [`evidence/metrics-sample.txt`](evidence/metrics-sample.txt):

```text
http_requests_total{method="POST",route="/tasks",status="201"} 15.0
http_requests_total{method="GET",route="/tasks/{task_id}",status="404"} 1.0
http_requests_total{method="POST",route="/tasks",status="422"} 1.0
```

The full `/metrics` output of the pod deployed in CI:
[`evidence/ci/deployment-evidence/metrics.txt`](evidence/ci/deployment-evidence/metrics.txt).

### Dashboard

Grafana dashboard **TaskFlow API** under demo traffic: 8.4 req/s, 0 % server errors,
p50 ≈ 2 ms and p95 ≈ 4.4 ms.

![Grafana dashboard](evidence/grafana-dashboard.png)

### Logs

One JSON object per line ([`evidence/sample-logs.jsonl`](evidence/sample-logs.jsonl); the logs of
the pod during the ZAP scan are in
[`evidence/ci/deployment-evidence/api-logs.jsonl`](evidence/ci/deployment-evidence/api-logs.jsonl)):

```json
{"time": "2026-12-18T19:14:11+0000", "level": "INFO", "logger": "taskflow", "message": "request", "method": "POST", "path": "/tasks", "route": "/tasks", "status": 201, "duration_ms": 2.81, "client": "172.24.0.1", "trace_id": "3e42a7564a806eb51f680a91c7a9786d"}
```

### Tracing

The log line above has `trace_id` `3e42a756…`, and the same trace in Jaeger:

![Jaeger trace](evidence/jaeger-trace.png)

Trace search for the `taskflow-api` service:

![Jaeger search](evidence/jaeger-search.png)

## Security scans

### SAST

| Tool | Errors | Warnings | Notes |
|---|---|---|---|
| Bandit | 0 | 0 | 0 |
| Semgrep | 0 | 0 | 0 |
| pip-audit | 39 dependencies audited, 0 known vulnerabilities | | |

The first scan's findings and their fixes: [PR #20](https://github.com/GrissaAbderrahmen/taskflow-api/pull/20)
(actions pinned to commit SHAs) and [PR #21](https://github.com/GrissaAbderrahmen/taskflow-api/pull/21)
(read-only Grafana filesystem). Live results:
[Security → Code scanning](https://github.com/GrissaAbderrahmen/taskflow-api/security/code-scanning).

### DAST (OWASP ZAP against the API deployed in kind)

| Scan | High | Medium | Low | Informational | Report |
|---|---|---|---|---|---|
| Before the fix | 0 | 0 | 2 | 3 | [Markdown](evidence/ci/dast-report-before-fix/zap-report.md), [HTML](evidence/ci/dast-report-before-fix/zap-report.html) |
| After the fix ([PR #22](https://github.com/GrissaAbderrahmen/taskflow-api/pull/22)) | 0 | 0 | 0 | 2 | [Markdown](evidence/ci/dast-report/zap-report.md), [HTML](evidence/ci/dast-report/zap-report.html) |

## Kubernetes

[`evidence/kubectl-get-all.txt`](evidence/kubectl-get-all.txt), from the local kind cluster:

```text
NAME                                READY   STATUS    RESTARTS   AGE
pod/grafana-594459b688-jdbfs        1/1     Running   0          25m
pod/jaeger-d7b488bdf-ffgnj          1/1     Running   0          41m
pod/prometheus-5df9d4d69-h7hrt      1/1     Running   0          25m
pod/taskflow-api-75cc77c54f-v5kpk   1/1     Running   0          17s
```

The API pod's probes, resources and security context:
[`evidence/k8s-api-hardening.json`](evidence/k8s-api-hardening.json).

## Peer review

Exchanged with **Mahmoud Amri** and his project
[spendly-devops](https://github.com/Mahmoud35amri/spendly-devops).

| Direction | Reviews | Points |
|---|---|---|
| Given | [#17](https://github.com/Mahmoud35amri/spendly-devops/pull/17#pullrequestreview-6423618192), [#21](https://github.com/Mahmoud35amri/spendly-devops/pull/21#pullrequestreview-6423617954), [#26](https://github.com/Mahmoud35amri/spendly-devops/pull/26#pullrequestreview-6423617357), [#28](https://github.com/Mahmoud35amri/spendly-devops/pull/28#pullrequestreview-6423617712) | Health check that always answers 200, an import loop with no limit, actions pinned to tags, an unpinned base image |
| Received | [#13](https://github.com/GrissaAbderrahmen/taskflow-api/pull/13#pullrequestreview-6423859184), [#17](https://github.com/GrissaAbderrahmen/taskflow-api/pull/17#pullrequestreview-6423859325), [#18](https://github.com/GrissaAbderrahmen/taskflow-api/pull/18#pullrequestreview-6423859430), [#21](https://github.com/GrissaAbderrahmen/taskflow-api/pull/21#pullrequestreview-6423859510) | Six points, all fixed in [#30](https://github.com/GrissaAbderrahmen/taskflow-api/pull/30) |

## GitHub workflow

- [Issues](https://github.com/GrissaAbderrahmen/taskflow-api/issues?q=is%3Aissue): one per task, plus one bug found on the dashboard (#23)
- [Pull requests](https://github.com/GrissaAbderrahmen/taskflow-api/pulls?q=is%3Apr): one per issue, each with its CI run, closed by squash merge
- `main` is protected: a pull request needs a green pipeline before it is merged
