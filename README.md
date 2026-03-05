# Claude Orchestrator

Async task queue and workflow orchestrator for the Claude API. Processes heterogeneous tasks in parallel with rate-limit backoff, modular handlers, and both CLI and HTTP interfaces.

## Quick Start

```bash
# 1. Clone and install
git clone https://github.com/nino-chavez/claude-orchestrator.git
cd claude-orchestrator
pip install -r requirements.txt

# 2. Configure
cp .env.example .env
# Edit .env with your Anthropic API key

# 3. Run the demo
python main.py
```

## Architecture

```
┌─────────────┐     ┌──────────────┐     ┌───────────────┐
│  Producer    │────▶│  asyncio     │────▶│  Worker Pool  │
│  (submit)   │     │  Queue       │     │  (N workers)  │
└─────────────┘     └──────────────┘     └───────┬───────┘
                                                  │
                                          ┌───────▼───────┐
                                          │  Handler       │
                                          │  Registry      │
                                          └───────┬───────┘
                                                  │
                                          ┌───────▼───────┐
                                          │  Claude API    │
                                          │  (async)       │
                                          └───────────────┘
```

Tasks are submitted to an `asyncio.Queue`, picked up by concurrent workers, routed through the handler registry to build prompts, and sent to Claude. Rate-limited requests are automatically re-queued with backoff.

## Usage

### CLI Mode

```python
from orchestrator import Orchestrator

orch = Orchestrator(max_workers=3)

orch.submit("code_gen", {"language": "Python", "spec": "merge two sorted lists"})
orch.submit("summarize", {"text": "Long article text here..."})
orch.submit("data_analysis", {"data": "Q1: $1.2M, Q2: $1.8M..."})

import asyncio
results = asyncio.run(orch.run())
```

### HTTP Mode (FastAPI)

```bash
uvicorn server:app --reload
```

**Submit a single task:**
```bash
curl -X POST http://localhost:8000/tasks \
  -H "Content-Type: application/json" \
  -d '{"handler": "code_gen", "payload": {"language": "Python", "spec": "fibonacci generator"}}'
```

**Submit a batch:**
```bash
curl -X POST http://localhost:8000/batch \
  -H "Content-Type: application/json" \
  -d '{
    "tasks": [
      {"handler": "code_gen", "payload": {"spec": "merge sort", "language": "Python"}},
      {"handler": "summarize", "payload": {"text": "Some long text..."}}
    ]
  }'
```

**Check task status:**
```bash
curl http://localhost:8000/tasks/{task_id}
```

## Built-in Handlers

| Handler | Payload | Description |
|---------|---------|-------------|
| `code_gen` | `{"language": "...", "spec": "..."}` | Generate production code |
| `summarize` | `{"text": "..."}` | Summarize text in bullet points |
| `data_analysis` | `{"data": "..."}` | Analyze data for insights |
| `raw` | `{"messages": [...]}` | Pass-through raw Claude messages |

## Writing Custom Handlers

```python
# In handlers.py
@register("my_handler")
def my_handler(payload: dict) -> list[dict]:
    return [{"role": "user", "content": f"Do something with {payload['input']}"}]
```

Then submit: `orch.submit("my_handler", {"input": "..."})`

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `ANTHROPIC_API_KEY` | (required) | Your Anthropic API key |
| `MAX_WORKERS` | `5` | Concurrent worker count |
| `DEFAULT_MODEL` | `claude-sonnet-4-20250514` | Default Claude model |

## Deployment

### Docker

```bash
docker build -t claude-orchestrator .
docker run -e ANTHROPIC_API_KEY=sk-ant-... -p 8000:8000 claude-orchestrator
```

### Scaling

- Adjust `MAX_WORKERS` to stay within your Anthropic rate limits
- Swap `asyncio.Queue` for Redis + [arq](https://github.com/samuelcolvin/arq) for distributed workers
- Run multiple FastAPI containers behind a load balancer with a shared Redis queue

## Project Tools

This repo includes two Claude Code development toolkits:

- **Specchain** — Spec-driven development workflow (`/new-spec`, `/create-spec`, `/implement-spec`)
- **Claude Docs Toolkit** — Documentation generation commands (`/init-docs`, `/doc-*`)

## License

MIT
