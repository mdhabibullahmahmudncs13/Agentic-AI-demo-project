#!/usr/bin/env python3
"""
checkpoint_tools.py — Manual, step-by-step verification of every tool function.

This script calls each tool individually with fresh database state, prints
EVERYTHING (inputs, return values, DB side effects), and asserts nothing
silently. You read the output, you confirm correctness.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE))

from app.storage import create_complaint, get_complaint, init_db, list_complaints
from app.tools import (
    check_department_availability,
    draft_routing_ticket,
    lookup_knowledge_base,
)

# ── Setup ─────────────────────────────────────────────────────────────────

# Blow away any existing DB so we start clean
db_path = _HERE / "data" / "campusfix.db"
for f in [db_path, db_path.with_suffix(".db-wal"), db_path.with_suffix(".db-shm")]:
    f.unlink(missing_ok=True)

init_db()
print(f"✅ Database initialised at {db_path}")
print()


# ═══════════════════════════════════════════════════════════════════════════
#  TOOL 1 — lookup_knowledge_base
# ═══════════════════════════════════════════════════════════════════════════

print("=" * 72)
print("  TOOL 1: lookup_knowledge_base")
print("=" * 72)

print("\n  [Test 1a] Exact-keyword match")
r = lookup_knowledge_base("wifi router not connecting")
print(f"    Input:  'wifi router not connecting'")
print(f"    found:  {r['found']}")
if r["found"]:
    print(f"    topic:  {r['topic']}")
    print(f"    score:  {r['relevance_score']}")
    print(f"    answer: {r['answer'][:100]}...")

print("\n  [Test 1b] Partial match (shared keywords)")
r = lookup_knowledge_base("sink drain clogged")
print(f"    Input:  'sink drain clogged'")
print(f"    found:  {r['found']}")
if r["found"]:
    print(f"    topic:  {r['topic']}")
    print(f"    score:  {r['relevance_score']}")

print("\n  [Test 1c] No match — garbage query")
r = lookup_knowledge_base("quantum physics observatory hours")
print(f"    Input:  'quantum physics observatory hours'")
print(f"    found:  {r['found']}")
print(f"    message: {r['message']}")

print()


# ═══════════════════════════════════════════════════════════════════════════
#  TOOL 2 — draft_routing_ticket
# ═══════════════════════════════════════════════════════════════════════════

print("=" * 72)
print("  TOOL 2: draft_routing_ticket")
print("=" * 72)

# Create a fresh complaint to route
c = create_complaint("The elevator in North Hall is making a grinding noise.")
cid = c.id
print(f"\n  [Setup] Created complaint:")
print(f"    id:        {cid}")
print(f"    raw_text:  {c.raw_text}")
print(f"    status:    {c.status}")
print(f"    category:  {c.category}")
print(f"    urgency:   {c.urgency}")
print(f"    action:    {c.action_taken}")

print(f"\n  [Test 2a] Route as structural/high")
ticket = draft_routing_ticket(
    complaint_id=cid,
    category="structural",
    urgency="high",
    summary="Elevator grinding — potential safety hazard, North Hall, 6th floor.",
)
print(f"    → Returned ticket:")
for k, v in ticket.items():
    if k == "drafted_message":
        print(f"      {k}:")
        for line in v.split("\n"):
            print(f"        {line}")
    else:
        print(f"      {k}: {v}")

# Verify the database was actually updated
updated = get_complaint(cid)
assert updated is not None, "Complaint vanished from DB!"
print(f"\n  [Verify] DB record after routing:")
print(f"    category:      {updated.category}")
print(f"    urgency:       {updated.urgency}")
print(f"    action_taken:  {updated.action_taken}")
assert updated.category == "structural"
assert updated.urgency == "high"
assert updated.action_taken == "routed"
print(f"    ✅ DB matches expected values")

# Create another complaint and route it differently
c2 = create_complaint("The campus Wi-Fi keeps dropping every 10 minutes.")
cid2 = c2.id
print(f"\n  [Test 2b] Route a different complaint as it_network/critical")
ticket2 = draft_routing_ticket(
    complaint_id=cid2,
    category="it_network",
    urgency="critical",
    summary="Wi-Fi outage affecting online exam submissions.",
)
print(f"    → Department: {ticket2['department']}")
print(f"    → Urgency:    {ticket2['urgency']}")

updated2 = get_complaint(cid2)
assert updated2 is not None
assert updated2.category == "it_network"
assert updated2.urgency == "critical"
assert updated2.action_taken == "routed"
print(f"    ✅ DB record verified")

# Check that our first complaint was NOT overwritten
recheck = get_complaint(cid)
assert recheck is not None
assert recheck.category == "structural"
assert recheck.urgency == "high"
print(f"    ✅ First complaint routing untouched (isolation verified)")

print()


# ═══════════════════════════════════════════════════════════════════════════
#  TOOL 3 — check_department_availability
# ═══════════════════════════════════════════════════════════════════════════

print("=" * 72)
print("  TOOL 3: check_department_availability")
print("=" * 72)

print("\n  [Test 3a] Available department")
r = check_department_availability("plumbing")
print(f"    department:               {r['department']}")
print(f"    available:                {r['available']}")
print(f"    next_available_in_minutes: {r['next_available_in_minutes']}")
assert r["available"] is True
assert r["next_available_in_minutes"] == 0

print("\n  [Test 3b] Unavailable department (busy)")
r = check_department_availability("electrical")
print(f"    department:               {r['department']}")
print(f"    available:                {r['available']}")
print(f"    next_available_in_minutes: {r['next_available_in_minutes']}")
assert r["available"] is False
assert r["next_available_in_minutes"] == 45

print("\n  [Test 3c] Unavailable department (structural, 2h wait)")
r = check_department_availability("structural")
print(f"    department:               {r['department']}")
print(f"    available:                {r['available']}")
print(f"    next_available_in_minutes: {r['next_available_in_minutes']}")
assert r["available"] is False
assert r["next_available_in_minutes"] == 120

print("\n  [Test 3d] Unknown department")
r = check_department_availability("astronomy")
print(f"    department:               astronomy")
print(f"    available:                {r['available']}")
print(f"    message:                  {r['message']}")
assert r["available"] is False
assert "Unknown department" in r["message"]

print("\n  [Test 3e) Known department (it_network)")
r = check_department_availability("it_network")
print(f"    department:               {r['department']}")
print(f"    available:                {r['available']}")
print(f"    next_available_in_minutes: {r['next_available_in_minutes']}")
assert r["available"] is True

print("\n  [Test 3f] Known department (other)")
r = check_department_availability("other")
print(f"    department:               {r['department']}")
print(f"    available:                {r['available']}")
print(f"    next_available_in_minutes: {r['next_available_in_minutes']}")
assert r["available"] is True

print()


# ═══════════════════════════════════════════════════════════════════════════
#  FINAL SUMMARY
# ═══════════════════════════════════════════════════════════════════════════

print("=" * 72)
print("  FINAL DATABASE STATE")
print("=" * 72)
all_complaints = list_complaints()
print(f"\n  Total complaints in DB: {len(all_complaints)}")
for i, comp in enumerate(all_complaints, 1):
    print(f"\n  [{i}] {comp.id[:12]}...")
    print(f"      raw_text:  {comp.raw_text[:60]}")
    print(f"      category:  {comp.category}")
    print(f"      urgency:   {comp.urgency}")
    print(f"      status:    {comp.status}")
    print(f"      action:    {comp.action_taken}")

print()
print("=" * 72)
print("  ✅  ALL CHECKPOINTS PASSED")
print("=" * 72)
