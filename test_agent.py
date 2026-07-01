"""
test_agent.py — Standalone test of the agent's reasoning.

Loads one complaint from the seed data, runs it through ``triage_complaint``,
and prints the full reasoning trail step by step so you can inspect every
model thought, tool call, and result before wiring this into the API.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE))

from app.storage import init_db


def _load_seed(index: int = 0) -> str:
    """Return the *index*-th complaint from ``data/seed_complaints.json``."""
    seed_path = _HERE / "data" / "seed_complaints.json"
    with open(seed_path) as f:
        complaints = json.load(f)
    return complaints[index]


def _print_reasoning_log(log: list[dict]) -> None:
    """Pretty-print the reasoning log so a human can follow the agent's thinking."""
    for i, entry in enumerate(log):
        if entry.get("step") == "progress":
            continue  # skip live progress markers
        step = entry.get("step", "")
        print(f"\n  ── Step {i + 1}: {step.upper()} ──")

        if step == "model_response":
            print(f"  {entry.get('content', '')}")

        elif step == "tool_call":
            name = entry.get("name", "?")
            args = entry.get("arguments", {})
            print(f"  🔧 Called: {name}")
            print(f"     Args:   {json.dumps(args, indent=4)}")

        elif step == "tool_result":
            name = entry.get("name", "?")
            result = entry.get("result", {})
            print(f"  📦 Result from {name}:")
            print(f"     {json.dumps(result, indent=4)}")

        else:
            print(f"  {entry}")


def _print_result(result: dict) -> None:
    """Print the final triage result in a clear, scannable format."""
    print("\n" + "=" * 72)
    print("  FINAL TRIAGE RESULT")
    print("=" * 72)
    print(f"  Complaint ID:  {result['complaint_id']}")
    print(f"  Category:      {result['category']}")
    print(f"  Urgency:       {result['urgency']}")
    print(f"  Action taken:  {result['action_taken']}")
    print(f"\n  Explanation:\n  {result['explanation']}")
    print(f"\n  Reasoning log: {len(result['reasoning_log'])} steps")
    print("=" * 72)


# ── Main ─────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    # Pick which seed complaint to test (0-9)
    seed_index = int(sys.argv[1]) if len(sys.argv) > 1 else 0

    print(f"Loading seed complaint #{seed_index}...\n")

    init_db()
    complaint_text = _load_seed(seed_index)

    print("─" * 72)
    print(f"  RAW COMPLAINT TEXT")
    print("─" * 72)
    print(f"  {complaint_text}")
    print("─" * 72)
    print()

    from app.agent import triage_complaint

    print("  Calling triage_complaint (this may take 10–30 seconds)...")
    print("  " + "─" * 50)

    result = triage_complaint(complaint_text)

    # Print reasoning log
    print("=" * 72)
    print("  REASONING LOG")
    print("=" * 72)
    _print_reasoning_log(result["reasoning_log"])

    # Print final result
    _print_result(result)
