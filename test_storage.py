#!/usr/bin/env python3
"""
Standalone test — exercises the storage layer in isolation.
Run:  python test_storage.py
"""

import sys
from pathlib import Path

# Ensure the project root is on sys.path so `import app` works
sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.storage import create_complaint, get_complaint, init_db, list_complaints, update_complaint


def main():
    init_db()
    print("=" * 60)
    print("CampusFix — Storage Layer Smoke Test")
    print("=" * 60)

    # --- CREATE ---
    print("\n1. Creating complaint...")
    c = create_complaint("The cafeteria served undercooked pasta again.")
    print(f"   id:         {c.id}")
    print(f"   raw_text:   {c.raw_text}")
    print(f"   category:   {c.category}")
    print(f"   urgency:    {c.urgency}")
    print(f"   status:     {c.status}")
    print(f"   created_at: {c.created_at}")
    assert c.status == "pending"
    assert c.category is None
    assert c.urgency is None

    # --- GET ---
    print("\n2. Fetching by id...")
    fetched = get_complaint(c.id)
    assert fetched is not None
    assert fetched.raw_text == c.raw_text
    print(f"   OK — raw_text matches")

    # --- UPDATE ---
    print("\n3. Updating complaint (triaging)...")
    updated = update_complaint(
        c.id,
        category="food",
        urgency="high",
        status="in_progress",
        action_taken="flagged_for_review",
        reasoning_log='[{"step": "classify", "result": "food-related"}]',
    )
    assert updated is not None
    assert updated.category == "food"
    assert updated.urgency == "high"
    assert updated.status == "in_progress"
    assert updated.action_taken == "flagged_for_review"
    assert updated.reasoning_log is not None
    print(f"   category:      {updated.category}")
    print(f"   urgency:       {updated.urgency}")
    print(f"   status:        {updated.status}")
    print(f"   action_taken:  {updated.action_taken}")
    print(f"   reasoning_log: {updated.reasoning_log[:60]}...")

    # --- LIST ---
    print("\n4. Listing all complaints...")
    all_c = list_complaints()
    print(f"   Total complaints: {len(all_c)}")
    assert len(all_c) >= 1
    assert all_c[0].id == c.id  # newest first

    # --- PARTIAL UPDATE ---
    print("\n5. Partial update (status only)...")
    partial = update_complaint(c.id, status="done")
    assert partial is not None
    assert partial.status == "done"
    assert partial.category == "food"  # unchanged
    assert partial.urgency == "high"   # unchanged
    print(f"   status -> done, category/urgency preserved")

    print("\n" + "=" * 60)
    print("All storage-layer checks passed!")
    print("=" * 60)


if __name__ == "__main__":
    main()
