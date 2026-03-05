# Developer Guide

## Prerequisites

- Python 3.11+
- An [Anthropic API key](https://console.anthropic.com/)

## Setup

```bash
git clone https://github.com/nino-chavez/claude-orchestrator.git
cd claude-orchestrator

# Create virtual environment
python -m venv .venv
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env: set ANTHROPIC_API_KEY
```

## Project Structure

```
claude-orchestrator/
├── models.py          # Task dataclass, TaskStatus enum
├── handlers.py        # Handler registry + built-in handlers
├── orchestrator.py    # Core async producer/consumer engine
├── main.py            # CLI demo entry point
├── server.py          # FastAPI HTTP wrapper
├── Dockerfile         # Container deployment
├── requirements.txt   # Python dependencies
├── .env.example       # Environment variable template
├── docs/              # Project documentation
├── specchain/         # Spec-driven dev workflow tooling
└── .claude/           # Claude Code agents and commands
    ├── agents/specchain/    # Specchain agent definitions
    └── commands/            # Doc toolkit + specchain commands
```

## Running

### CLI mode

```bash
python main.py
```

Submits 4 demo tasks (2x code_gen, 1x summarize, 1x data_analysis) and prints results.

### HTTP server mode

```bash
uvicorn server:app --reload --port 8000
```

API docs available at `http://localhost:8000/docs` (Swagger UI).

### Docker

```bash
docker build -t claude-orchestrator .
docker run -e ANTHROPIC_API_KEY=sk-ant-... -p 8000:8000 claude-orchestrator
```

## Adding a Handler

1. Open `handlers.py`
2. Add a decorated function:

```python
@register("translate")
def translate(payload: dict) -> list[dict]:
    src = payload.get("source_lang", "English")
    tgt = payload["target_lang"]
    text = payload["text"]
    return [
        {
            "role": "user",
            "content": f"Translate the following from {src} to {tgt}. Return only the translation.\n\n{text}",
        }
    ]
```

3. Submit it:

```python
orch.submit("translate", {"target_lang": "Spanish", "text": "Hello world"})
```

### Handler Contract

A handler is any function that:
- Takes `payload: dict[str, Any]`
- Returns `list[dict]` — a list of Claude message objects (`{"role": "...", "content": "..."}`)

The orchestrator handles everything else: queuing, concurrency, API calls, error handling, and state tracking.

## Configuration

All config is via environment variables:

| Variable | Default | Notes |
|----------|---------|-------|
| `ANTHROPIC_API_KEY` | (required) | Set in `.env` or export directly |
| `MAX_WORKERS` | `5` | Number of concurrent Claude API calls |
| `DEFAULT_MODEL` | `claude-sonnet-4-20250514` | Can be overridden per-task |

Per-task model override:

```python
orch.submit("code_gen", {"spec": "..."}, model="claude-opus-4-20250514")
```

## Key Patterns

### Producer/Consumer

`Orchestrator.submit()` is the producer — it creates tasks and puts them on the queue. `Orchestrator._worker()` is the consumer — N instances run concurrently, each pulling from the shared queue.

### Rate Limit Recovery

When Claude returns a 429, the worker:
1. Resets task to PENDING
2. Sleeps 5 seconds
3. Re-queues the task
4. Calls `task_done()` so `queue.join()` accounting stays correct

The task will be picked up by the next available worker.

### State Tracking

Every task is stored in `Orchestrator.tasks` (dict keyed by task ID). Status transitions:

```
PENDING → PROCESSING → COMPLETED
                    └→ FAILED
                    └→ PENDING (rate limited, re-queued)
```
