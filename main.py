#!/usr/bin/env python3
"""CLI entry point — demonstrates the producer/consumer pattern."""

import asyncio
import json
import logging

from orchestrator import Orchestrator

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(name)-14s  %(levelname)-7s  %(message)s",
    datefmt="%H:%M:%S",
)


async def main():
    orch = Orchestrator(max_workers=3)

    # ── Submit a batch of heterogeneous tasks ─────────────────────────
    orch.submit("code_gen", {"language": "Python", "spec": "A function that merges two sorted lists in O(n) time."})
    orch.submit("code_gen", {"language": "TypeScript", "spec": "A debounce utility function with generic types."})
    orch.submit("summarize", {"text": "Quantum computing uses qubits that can exist in superposition, allowing parallel computation. Unlike classical bits (0 or 1), qubits leverage entanglement and interference to solve certain problems exponentially faster, such as factoring large numbers (Shor's algorithm) and searching unsorted databases (Grover's algorithm)."})
    orch.submit("data_analysis", {"data": "Q1: $1.2M, Q2: $1.8M, Q3: $1.1M, Q4: $2.4M. Marketing spend: Q1 $200K, Q2 $400K, Q3 $150K, Q4 $500K."})

    # ── Run all tasks concurrently ────────────────────────────────────
    results = await orch.run()

    print("\n" + "=" * 60)
    print(json.dumps(orch.summary(), indent=2))
    print("=" * 60)

    for task in results:
        print(f"\n── Task {task.id} [{task.handler}] → {task.status.value}")
        if task.result:
            print(task.result[:500])
        if task.error:
            print(f"  ERROR: {task.error}")


if __name__ == "__main__":
    asyncio.run(main())
