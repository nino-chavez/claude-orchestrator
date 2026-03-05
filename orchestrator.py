"""Core orchestrator — async producer/consumer with rate-limit-aware workers."""

from __future__ import annotations

import asyncio
import logging
import os
import time
from typing import Any

import anthropic

import handlers
from models import Task, TaskStatus

log = logging.getLogger("orchestrator")


class Orchestrator:
    def __init__(
        self,
        max_workers: int | None = None,
        default_model: str | None = None,
    ):
        self.max_workers = max_workers or int(os.getenv("MAX_WORKERS", "5"))
        self.default_model = default_model or os.getenv(
            "DEFAULT_MODEL", "claude-sonnet-4-20250514"
        )
        self.client = anthropic.AsyncAnthropic()  # reads ANTHROPIC_API_KEY from env
        self.queue: asyncio.Queue[Task] = asyncio.Queue()
        self.tasks: dict[str, Task] = {}  # id -> Task
        self._workers: list[asyncio.Task] = []

    # ── Public API ────────────────────────────────────────────────────

    def submit(self, handler: str, payload: dict[str, Any], **kwargs) -> Task:
        """Add a task to the queue. Returns the Task object for tracking."""
        task = Task(handler=handler, payload=payload, **kwargs)
        self.tasks[task.id] = task
        self.queue.put_nowait(task)
        log.info("Submitted task %s [%s]", task.id, handler)
        return task

    async def run(self) -> list[Task]:
        """Start workers, drain the queue, then return all completed tasks."""
        self._workers = [
            asyncio.create_task(self._worker(i)) for i in range(self.max_workers)
        ]
        await self.queue.join()  # block until every task is done
        for w in self._workers:
            w.cancel()
        return list(self.tasks.values())

    def summary(self) -> dict[str, Any]:
        by_status = {}
        for t in self.tasks.values():
            by_status.setdefault(t.status.value, []).append(t.id)
        return {"total": len(self.tasks), "by_status": by_status}

    # ── Worker loop ───────────────────────────────────────────────────

    async def _worker(self, worker_id: int):
        while True:
            task = await self.queue.get()
            task.status = TaskStatus.PROCESSING
            log.info("Worker %d picked up task %s", worker_id, task.id)

            try:
                build_messages = handlers.get(task.handler)
                messages = build_messages(task.payload)
                model = task.model or self.default_model

                response = await self._call_claude(messages, model)
                task.result = response
                task.status = TaskStatus.COMPLETED
                log.info("Task %s completed", task.id)
            except anthropic.RateLimitError:
                log.warning("Rate limited on task %s — re-queuing after backoff", task.id)
                task.status = TaskStatus.PENDING
                await asyncio.sleep(5)
                self.queue.put_nowait(task)
            except Exception as exc:
                task.status = TaskStatus.FAILED
                task.error = str(exc)
                log.error("Task %s failed: %s", task.id, exc)
            finally:
                task.completed_at = time.time()
                self.queue.task_done()

    async def _call_claude(self, messages: list[dict], model: str) -> str:
        resp = await self.client.messages.create(
            model=model,
            max_tokens=4096,
            messages=messages,
        )
        return resp.content[0].text
