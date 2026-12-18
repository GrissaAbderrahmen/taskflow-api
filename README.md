# TaskFlow API

[![CI/CD](https://github.com/GrissaAbderrahmen/taskflow-api/actions/workflows/ci-cd.yml/badge.svg)](https://github.com/GrissaAbderrahmen/taskflow-api/actions/workflows/ci-cd.yml)

A small task-manager REST API built with FastAPI, used to practice DevOps end to end:
CI/CD, Docker, Kubernetes, observability and security scanning.

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload
```

Interactive API docs: <http://localhost:8000/docs>

## Run the tests

```bash
pytest
ruff check .
```

## Endpoints

| Method | Path | Description |
|---|---|---|
| GET | `/health` | Health check |
| GET | `/tasks?done=true\|false` | List tasks, optionally filtered |
| POST | `/tasks` | Create a task |
| GET | `/tasks/{id}` | Get one task |
| PATCH | `/tasks/{id}` | Update some fields of a task |
| DELETE | `/tasks/{id}` | Delete a task |
