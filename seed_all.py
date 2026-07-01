#!/usr/bin/env python3
"""
seed_all.py — Submit all 10 seed complaints through the API and print results.

Usage:
    python seed_all.py                    # default: http://localhost:8000
    python seed_all.py http://localhost:9999
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

_HERE = Path(__file__).resolve().parent

SEED_PATH = _HERE / "data" / "seed_complaints.json"
DEFAULT_BASE = "http://localhost:8000"


def _load_seeds() -> list[str]:
    with open(SEED_PATH) as f:
        return json.load(f)


def _post_complaint(base: str, text: str) -> dict | None:
    """POST a complaint to the API. Returns the response dict or None on error."""
    import httpx

    url = f"{base}/complaints"
    try:
        with httpx.Client(timeout=120) as client:
            resp = client.post(url, json={"text": text})
            resp.raise_for_status()
            return resp.json()
    except httpx.HTTPStatusError as e:
        body = e.response.text[:200]
        print(f"      ❌ HTTP {e.response.status_code}: {body}")
        return None
    except Exception as e:
        print(f"      ❌ {type(e).__name__}: {e}")
        return None


def _truncate(text: str, max_len: int = 55) -> str:
    if len(text) <= max_len:
        return text
    return text[: max_len - 3] + "..."


def _print_table(results: list[dict]) -> None:
    """Print a tidy summary table of all triaged complaints."""
    print()
    print("=" * 90)
    print("  SEED COMPLAINT TRIAGE — SUMMARY")
    print("=" * 90)
    print(f"  {'#':<4} {'Complaint':<58} {'Category':<14} {'Urgency':<10} {'Action':<18}")
    print(f"  {'-'*4} {'-'*58} {'-'*14} {'-'*10} {'-'*18}")

    ok = 0
    fail = 0
    for i, r in enumerate(results, 1):
        if r is None:
            print(f"  {i:<4} {'❌ FAILED':<58} {'':<14} {'':<10} {'':<18}")
            fail += 1
        else:
            text = _truncate(r.get("raw_text", ""))
            cat = (r.get("category") or "—") or "—"
            urg = (r.get("urgency") or "—") or "—"
            act = (r.get("action_taken") or "—") or "—"
            print(f"  {i:<4} {text:<58} {cat:<14} {urg:<10} {act:<18}")
            ok += 1

    print(f"  {'-'*4} {'-'*58} {'-'*14} {'-'*10} {'-'*18}")
    print(f"  {'':<4} {'✅ Succeeded:' + str(ok):<58} {'❌ Failed:' + str(fail):<14}")
    print("=" * 90)
    print()


def _print_detailed(results: list[dict]) -> None:
    """Print detailed results for each complaint."""
    for i, r in enumerate(results, 1):
        if r is None:
            continue
        print(f"\n{'─' * 72}")
        print(f"  [{i}] {r.get('id', '?')[:12]}...")
        print(f"  Text:     {r.get('raw_text', '?')[:80]}")
        print(f"  Category: {r.get('category', '?')}")
        print(f"  Urgency:  {r.get('urgency', '?')}")
        print(f"  Action:   {r.get('action_taken', '?')}")
        print(f"  Status:   {r.get('status', '?')}")
        rl = r.get("reasoning_log")
        if rl:
            try:
                steps = json.loads(rl) if isinstance(rl, str) else rl
                print(f"  Reasoning: {len(steps)} steps")
            except (json.JSONDecodeError, TypeError):
                print(f"  Reasoning: (raw) {str(rl)[:100]}")


if __name__ == "__main__":
    base = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_BASE
    seeds = _load_seeds()
    total = len(seeds)

    print(f"Seeding {total} complaints via {base}/complaints ...")
    print()

    results: list[dict | None] = []

    for i, text in enumerate(seeds, 1):
        print(f"  [{i}/{total}] POSTing complaint...", end=" ", flush=True)
        t0 = time.time()
        resp = _post_complaint(base, text)
        elapsed = time.time() - t0
        if resp:
            print(f"✅ {resp['category']}/{resp['urgency']} ({elapsed:.1f}s)")
        else:
            print(f"❌ ({elapsed:.1f}s)")
        results.append(resp)

    _print_table(results)

    print("Detailed results:")
    _print_detailed(results)
