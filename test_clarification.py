#!/usr/bin/env python3
"""
test_clarification.py — Verify the agent asks for clarification on vague complaints.

Feeds a deliberately ambiguous complaint to the agent and checks that it
calls ask_clarification instead of forcing a category/urgency verdict.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE))

from app.storage import init_db

# Deliberately vague complaints that should trigger clarification
VAGUE_COMPLAINTS = [
    "something's wrong in my room",
    "I need help with something in my dorm",
    "can someone come check my room, there's an issue",
    "there's a problem with my apartment, I'm not sure what category it falls under",
]

if __name__ == "__main__":
    init_db()

    # Clear the DB for a clean test
    db_path = _HERE / "data" / "campusfix.db"
    for f in [db_path, db_path.with_suffix(".db-wal"), db_path.with_suffix(".db-shm")]:
        f.unlink(missing_ok=True)
    init_db()

    from app.agent import triage_complaint

    results = []
    for i, text in enumerate(VAGUE_COMPLAINTS):
        print(f"\n{'=' * 72}")
        print(f"  TEST #{i + 1}")
        print(f"{'=' * 72}")
        print(f"  Complaint: \"{text}\"")
        print(f"{'─' * 72}")

        result = triage_complaint(text)
        results.append(result)

        print(f"\n  Result:")
        print(f"    action_taken:           {result.get('action_taken')}")
        print(f"    category:               {result.get('category')}")
        print(f"    urgency:                {result.get('urgency')}")
        print(f"    clarification_question:  {result.get('clarification_question')}")
        print(f"    explanation:            {result.get('explanation')}")

        # Check if the agent asked for clarification
        if result.get("action_taken", "").startswith("needs_clarification"):
            q = result.get("clarification_question", "")
            print(f"  ✅ Asked for clarification: \"{q}\"")
        else:
            print(f"  ❌ Did NOT ask for clarification — guessed {result.get('category')}/{result.get('urgency')}")

        print(f"\n  Steps:")
        for step in result.get("reasoning_log", []):
            if step.get("step") == "tool_call":
                name = step.get("name")
                args = step.get("arguments", {})
                print(f"    🔧 {name}: {json.dumps(args, ensure_ascii=False)}")

    print(f"\n{'=' * 72}")
    successes = sum(
        1 for r in results
        if r.get("action_taken", "").startswith("needs_clarification")
    )
    print(f"  CLARIFICATION REQUESTS: {successes}/{len(VAGUE_COMPLAINTS)}")
    print(f"{'=' * 72}")
