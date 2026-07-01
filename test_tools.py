#!/usr/bin/env python3
"""
test_tools.py — Smoke-test the three tool functions in complete isolation.

Each test uses fake/hardcoded arguments and prints structured results so you
can visually confirm correctness before any LLM ever touches these tools.
"""

from __future__ import annotations

import sys
from pathlib import Path

# Ensure the project root is on sys.path so ``app`` is importable.
_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE))

from app.storage import init_db, create_complaint, get_complaint
from app.tools import (
    check_department_availability,
    draft_routing_ticket,
    lookup_knowledge_base,
)


def test_lookup_knowledge_base() -> None:
    print("=" * 60)
    print("  Tool 1: lookup_knowledge_base")
    print("=" * 60)

    # Exact-match query
    result = lookup_knowledge_base("wifi router not working")
    print(f"  Query: 'wifi router not working'")
    print(f"  Found:  {result['found']}")
    if result["found"]:
        print(f"  Topic:  {result['topic']}")
        print(f"  Score:  {result['relevance_score']}")
        print(f"  Answer: {result['answer'][:80]}...")
    print()

    # Partial-match query
    result = lookup_knowledge_base("bathroom sink is clogged")
    print(f"  Query: 'bathroom sink is clogged'")
    print(f"  Found:  {result['found']}")
    if result["found"]:
        print(f"  Topic:  {result['topic']}")
        print(f"  Score:  {result['relevance_score']}")
    print()

    # No-match query
    result = lookup_knowledge_base("quantum physics lab hours")
    print(f"  Query: 'quantum physics lab hours'")
    print(f"  Found:  {result['found']}")
    print(f"  Message: {result['message']}")
    print()


def test_draft_routing_ticket() -> None:
    print("=" * 60)
    print("  Tool 2: draft_routing_ticket")
    print("=" * 60)

    # Create a throwaway complaint so we have a real ID in the DB
    complaint = create_complaint(
        "The elevator in North Hall is making a grinding noise."
    )
    cid = complaint.id
    print(f"  Created throwaway complaint: {cid}")
    print(f"    raw_text: {complaint.raw_text[:60]}...")
    print(f"    status before routing: {complaint.status}")
    print()

    # Route it
    ticket = draft_routing_ticket(
        complaint_id=cid,
        category="structural",
        urgency="high",
        summary="Elevator grinding noise in North Hall, safety concern.",
    )

    print(f"  Ticket:")
    print(f"    ticket_id:   {ticket['ticket_id']}")
    print(f"    department:  {ticket['department']}")
    print(f"    urgency:     {ticket['urgency']}")
    print(f"    category:    {ticket['category']}")
    print(f"    drafted_message:")
    for line in ticket["drafted_message"].split("\n"):
        print(f"      {line}")
    print()

    # Verify the complaint was actually updated in the DB
    from app.storage import get_complaint

    updated = get_complaint(cid)
    assert updated is not None
    assert updated.category == "structural", f"Expected structural, got {updated.category}"
    assert updated.urgency == "high", f"Expected high, got {updated.urgency}"
    assert updated.action_taken == "routed", f"Expected routed, got {updated.action_taken}"
    print("  ✅ DB record verified: category, urgency, action_taken all set correctly.")
    print()


def test_check_department_availability() -> None:
    print("=" * 60)
    print("  Tool 3: check_department_availability")
    print("=" * 60)

    # Available department
    result = check_department_availability("plumbing")
    print(f"  Department: plumbing")
    print(f"    available:                {result['available']}")
    print(f"    next_available_in_minutes: {result['next_available_in_minutes']}")
    print()

    # Unavailable department
    result = check_department_availability("electrical")
    print(f"  Department: electrical")
    print(f"    available:                {result['available']}")
    print(f"    next_available_in_minutes: {result['next_available_in_minutes']}")
    print()

    # Unknown department
    result = check_department_availability("astronomy")
    print(f"  Department: astronomy")
    print(f"    available: {result['available']}")
    print(f"    message:   {result['message']}")
    print()


if __name__ == "__main__":
    # Ensure DB is initialized
    init_db()

    test_lookup_knowledge_base()
    test_draft_routing_ticket()
    test_check_department_availability()

    print("=" * 60)
    print("  ✅ All tool tests passed.")
    print("=" * 60)
