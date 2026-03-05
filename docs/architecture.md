# Architecture

## System Overview

Claude Orchestrator is a lightweight Python application (~324 LOC) that manages parallel Claude API calls using the async producer/consumer pattern.

## Core Components

### 1. Models (`models.py`)

Defines the `Task` dataclass and `TaskStatus` enum. Each task carries:
- A handler name (routes to the correct prompt builder)
- A payload dict (handler-specific input)
- Status tracking (pending → processing → completed/failed)
- Timestamps and optional model override

### 2. Handler Registry (`handlers.py`)

A decorator-based registry that maps handler names to prompt-building functions. Each handler takes a payload dict and returns a list of Claude message dicts.

```
@register("name") → _registry["name"] = fn
handlers.get("name") → fn(payload) → [{"role": "user", "content": "..."}]
```

This is the primary extension point. New task types are added by writing a handler function — no changes to the orchestrator or server.

### 3. Orchestrator (`orchestrator.py`)

The core engine. Manages:
- **Task queue** — `asyncio.Queue` for backpressure-aware task distribution
- **Worker pool** — N async coroutines consuming from the queue
- **Task state** — In-memory dict tracking all submitted tasks
- **Rate limit handling** — Catches `RateLimitError`, backs off 5s, re-queues

#### Execution Flow

```
submit(handler, payload)
  → Task created, added to queue + tasks dict

run()
  → Spawns N worker coroutines
  → Each worker loops: get task → build messages → call Claude → store result
  → queue.join() blocks until all tasks complete
  → Workers cancelled, results returned
```

#### Rate Limit Strategy

On `anthropic.RateLimitError`:
1. Task status reset to PENDING
2. Sleep 5 seconds (backoff)
3. Task re-queued for retry
4. `queue.task_done()` called to keep join counter accurate

### 4. FastAPI Server (`server.py`)

HTTP wrapper exposing three endpoints:

| Method | Path | Description |
|--------|------|-------------|
| POST | `/tasks` | Submit single task (returns immediately with task ID) |
| POST | `/batch` | Submit multiple tasks, wait for all to complete |
| GET | `/tasks/{id}` | Get task status and result |
| GET | `/tasks` | Get summary of all tasks by status |

### 5. CLI Entry (`main.py`)

Demo script that submits 4 tasks across different handlers and runs them with 3 workers.

## Data Flow

```
User Input
  │
  ▼
[server.py or main.py]  ──submit()──▶  Orchestrator.queue
                                              │
                                    ┌─────────┼─────────┐
                                    ▼         ▼         ▼
                                Worker 0  Worker 1  Worker 2
                                    │         │         │
                                    ▼         ▼         ▼
                              handlers.get() → build messages
                                    │         │         │
                                    ▼         ▼         ▼
                              AsyncAnthropic.messages.create()
                                    │         │         │
                                    ▼         ▼         ▼
                              task.result = response.content[0].text
```

## Design Decisions

| Decision | Rationale |
|----------|-----------|
| `asyncio.Queue` over Redis | Simplicity for single-process use; Redis swap documented for scaling |
| Handler registry pattern | Decouples task logic from queue infrastructure; new tasks = new function only |
| Dataclass over Pydantic for Task | Internal model doesn't need serialization validation; Pydantic used at API boundary |
| In-memory task store | Sufficient for batch processing; persistent store (DB/Redis) needed for long-running server |
| 5s flat backoff on rate limit | Simple starting point; exponential backoff would be a natural improvement |

## Limitations

- **No persistence** — tasks are lost on process crash (use Redis/DB for production)
- **No authentication** — FastAPI endpoints are open (add middleware for production)
- **Single-process** — horizontal scaling requires shared queue backend
- **Flat backoff** — could benefit from exponential backoff with jitter
