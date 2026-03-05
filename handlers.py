"""Task handlers — the swappable "task logic" layer.

Each handler is a plain function that receives the task payload (dict) and
returns the list of messages to send to Claude.  Register new handlers by
decorating them with @register.
"""

from __future__ import annotations

from typing import Any, Callable

# handler_name -> callable(payload) -> messages list
_registry: dict[str, Callable[[dict[str, Any]], list[dict]]] = {}


def register(name: str):
    """Decorator to register a handler by name."""

    def decorator(fn: Callable[[dict[str, Any]], list[dict]]):
        _registry[name] = fn
        return fn

    return decorator


def get(name: str) -> Callable[[dict[str, Any]], list[dict]]:
    if name not in _registry:
        raise KeyError(f"Unknown handler '{name}'. Registered: {list(_registry)}")
    return _registry[name]


# ── Built-in handlers ────────────────────────────────────────────────


@register("code_gen")
def code_gen(payload: dict[str, Any]) -> list[dict]:
    lang = payload.get("language", "Python")
    spec = payload["spec"]
    return [
        {
            "role": "user",
            "content": (
                f"Generate clean, production-ready {lang} code for the following spec. "
                f"Return ONLY code, no explanation.\n\n{spec}"
            ),
        }
    ]


@register("summarize")
def summarize(payload: dict[str, Any]) -> list[dict]:
    return [
        {
            "role": "user",
            "content": (
                "Summarize the following text in 3-5 bullet points:\n\n"
                + payload["text"]
            ),
        }
    ]


@register("data_analysis")
def data_analysis(payload: dict[str, Any]) -> list[dict]:
    return [
        {
            "role": "user",
            "content": (
                "Analyze the following data and provide key insights, trends, "
                "and anomalies:\n\n" + payload["data"]
            ),
        }
    ]


@register("raw")
def raw(payload: dict[str, Any]) -> list[dict]:
    """Pass-through: payload must contain a 'messages' key."""
    return payload["messages"]
