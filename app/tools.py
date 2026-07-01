"""
app/tools.py — Tool functions that the agent can invoke.

Each tool is a pure Python function, fully independent of any LLM.
Tools are registered here and imported by agent.py.

Functions:
  lookup_knowledge_base(query)      — best-match FAQ lookup (naive keyword matching)
  draft_routing_ticket(complaint_id,
                       category, urgency, summary) — update complaint with routing info
  check_department_availability(dept) — check if a department is free to handle work
  ask_clarification(question, complaint_id) — flag a complaint as needing more info
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.storage import update_complaint

# ── Path helpers ──────────────────────────────────────────────────────────

_DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def _load_json(filename: str) -> Any:
    with open(_DATA_DIR / filename) as f:
        return json.load(f)


# ── Department mapping ────────────────────────────────────────────────────

CATEGORY_TO_DEPARTMENT: dict[str, str] = {
    "electrical": "electrical",
    "plumbing": "plumbing",
    "it_network": "it_network",
    "structural": "structural",
    "other": "other",
}

# ── Tool 1: Knowledge Base Lookup ────────────────────────────────────────


def lookup_knowledge_base(query: str) -> dict:
    """
    Find the best-matching FAQ entry for a natural-language query.

    Matching is naive — it splits the query into lowercase words and scores
    each knowledge-base entry by how many of its keywords appear in the query.
    Returns the top match with a relevance score, or a "not found" result.
    """
    entries = _load_json("knowledge_base.json")
    query_words = set(query.lower().split())

    best: dict | None = None
    best_score = 0

    for entry in entries:
        # Build a set of searchable terms from topic + keywords
        searchable = set(entry["keywords"])
        searchable.update(entry["topic"].lower().split())
        score = sum(1 for w in query_words if w in searchable)

        if score > best_score:
            best_score = score
            best = entry

    if best and best_score > 0:
        return {
            "found": True,
            "topic": best["topic"],
            "answer": best["answer"],
            "relevance_score": best_score,
        }

    return {
        "found": False,
        "message": f"No knowledge-base entry found matching '{query}'.",
    }

# ── Tool 2: Routing Ticket ───────────────────────────────────────────────


def draft_routing_ticket(
    complaint_id: str,
    category: str,
    urgency: str,
    summary: str,
) -> dict:
    """
    Assign a complaint to the appropriate department and update its record.

    * Maps *category* to a department name.
    * Builds a short drafted message for the department.
    * Persists the routing decision back to the complaints table via
      ``storage.update_complaint``.
    * Returns a ticket dict with the full routing information.
    """
    department = CATEGORY_TO_DEPARTMENT.get(category, "other")

    drafted_message = (
        f"[ROUTING] {department.upper()} — {urgency.upper()} priority.\n"
        f"Summary: {summary}\n"
        f"Action: Reviewed by triage agent and routed to {department}."
    )

    # Persist routing info to the complaint record
    update_complaint(
        complaint_id,
        category=category,
        urgency=urgency,
        action_taken="routed",
    )

    return {
        "ticket_id": complaint_id,
        "department": department,
        "urgency": urgency,
        "category": category,
        "drafted_message": drafted_message,
    }

# ── Tool 3: Department Availability ──────────────────────────────────────


def check_department_availability(department: str) -> dict:
    """
    Return availability information for a campus department.

    Reads ``data/department_availability.json`` and returns the entry
    for *department*, or a not-found message if the department is unknown.
    """
    availability = _load_json("department_availability.json")

    entry = availability.get(department)
    if entry is None:
        known = list(availability.keys())
        return {
            "available": False,
            "message": (
                f"Unknown department '{department}'. "
                f"Known departments: {', '.join(known)}."
            ),
        }

    return {
        "department": department,
        "available": entry["available"],
        "next_available_in_minutes": entry["next_available_in_minutes"],
    }

# ── Tool 4: Ask Clarification ────────────────────────────────────────────


def ask_clarification(complaint_id: str, question: str) -> dict:
    """
    Flag a complaint as needing more information before it can be triaged.

    Updates the complaint's status to ``needs_clarification`` and stores the
    question in ``action_taken`` so a human operator sees what to ask.
    """
    # Store the question in action_taken so it's visible in the API/dashboard
    update_complaint(
        complaint_id,
        status="needs_clarification",
        action_taken=f"needs_clarification: {question}",
    )
    return {
        "complaint_id": complaint_id,
        "question": question,
        "status": "needs_clarification",
        "message": f"Complaint flagged as needing clarification: {question}",
    }
