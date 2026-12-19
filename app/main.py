"""TaskFlow API: a small task-manager REST API."""

from datetime import UTC, datetime
from itertools import count
from threading import Lock

from fastapi import FastAPI, HTTPException, Request, Response, status
from prometheus_client import Gauge
from pydantic import BaseModel, Field, field_validator

from app.observability import setup_observability

app = FastAPI(title="TaskFlow API", version="1.0.0", description="A small task-manager REST API.")
setup_observability(app)
MAX_TASKS = 10_000  # the store lives in memory: a cap answers 507 instead of an OOM kill

# Fixes for the OWASP ZAP findings (OWASP REST Security Cheat Sheet headers).
SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Cross-Origin-Resource-Policy": "same-origin",
    "Cache-Control": "no-store",
}


@app.middleware("http")
async def security_headers(request: Request, call_next) -> Response:
    response = await call_next(request)
    response.headers.update(SECURITY_HEADERS)
    if not request.url.path.startswith(("/docs", "/redoc")):  # Swagger UI needs its CDN scripts
        response.headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
    return response


class TaskIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=2000)
    done: bool = False


class TaskPatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    done: bool | None = None

    @field_validator("*")
    @classmethod
    def not_null(cls, value):  # leave a field out to keep it; an explicit null is an error
        if value is None:
            raise ValueError("must not be null")
        return value


class Task(TaskIn):
    id: int
    created_at: datetime


class Store:
    """Thread-safe in-memory storage. Each running instance has its own store."""

    def __init__(self) -> None:
        self.tasks: dict[int, Task] = {}
        self.ids = count(1)
        self.lock = Lock()

    def get(self, task_id: int) -> Task:
        task = self.tasks.get(task_id)  # one lookup: a concurrent DELETE gives a 404, not a 500
        if task is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, f"Task {task_id} not found")
        return task


store = Store()
Gauge("taskflow_tasks", "Tasks currently stored").set_function(lambda: len(store.tasks))


@app.get("/health", tags=["ops"])
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/tasks", response_model=list[Task], tags=["tasks"])
def list_tasks(done: bool | None = None) -> list[Task]:
    with store.lock:
        tasks = list(store.tasks.values())
    return [t for t in tasks if done is None or t.done == done]


@app.post("/tasks", response_model=Task, status_code=status.HTTP_201_CREATED, tags=["tasks"])
def create_task(body: TaskIn) -> Task:
    with store.lock:
        if len(store.tasks) >= MAX_TASKS:
            raise HTTPException(status.HTTP_507_INSUFFICIENT_STORAGE, "Task limit reached")
        task = Task(id=next(store.ids), created_at=datetime.now(UTC), **body.model_dump())
        store.tasks[task.id] = task
    return task


@app.get("/tasks/{task_id}", response_model=Task, tags=["tasks"])
def get_task(task_id: int) -> Task:
    return store.get(task_id)


@app.patch("/tasks/{task_id}", response_model=Task, tags=["tasks"])
def update_task(task_id: int, body: TaskPatch) -> Task:
    changes = body.model_dump(exclude_unset=True)
    with store.lock:
        task = store.get(task_id).model_copy(update=changes)
        store.tasks[task_id] = task
    return task


@app.delete("/tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["tasks"])
def delete_task(task_id: int) -> Response:
    with store.lock:
        store.get(task_id)
        del store.tasks[task_id]
    return Response(status_code=status.HTTP_204_NO_CONTENT)
