"""FastAPI wrapper — exposes the orchestrator as an HTTP service."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from orchestrator import Orchestrator

orch = Orchestrator()


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    # cleanup if needed


app = FastAPI(title="Claude Task Orchestrator", lifespan=lifespan)


class TaskRequest(BaseModel):
    handler: str
    payload: dict[str, Any]
    model: str | None = None


class BatchRequest(BaseModel):
    tasks: list[TaskRequest]


@app.post("/tasks")
async def submit_task(req: TaskRequest):
    task = orch.submit(req.handler, req.payload, model=req.model)
    return {"id": task.id, "status": task.status.value}


@app.post("/batch")
async def submit_batch(req: BatchRequest):
    """Submit multiple tasks and run them all concurrently."""
    ids = []
    for t in req.tasks:
        task = orch.submit(t.handler, t.payload, model=t.model)
        ids.append(task.id)
    results = await orch.run()
    return {
        "summary": orch.summary(),
        "results": [
            {
                "id": t.id,
                "handler": t.handler,
                "status": t.status.value,
                "result": t.result,
                "error": t.error,
            }
            for t in results
        ],
    }


@app.get("/tasks/{task_id}")
async def get_task(task_id: str):
    task = orch.tasks.get(task_id)
    if not task:
        raise HTTPException(404, "Task not found")
    return {
        "id": task.id,
        "handler": task.handler,
        "status": task.status.value,
        "result": task.result,
        "error": task.error,
    }


@app.get("/tasks")
async def list_tasks():
    return orch.summary()
