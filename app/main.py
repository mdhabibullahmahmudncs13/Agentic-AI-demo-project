"""
app/main.py — FastAPI application entry point.

Serves the REST API for the CampusFix complaint system.

Routes
------
GET  /health            — Health check
POST /complaints        — Submit a complaint for triage
GET  /complaints        — List all complaints (newest first)
GET  /complaints/{id}   — Get a single complaint with reasoning trail

Start the server with:
    uvicorn app.main:app --reload
"""

from __future__ import annotations

import json

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from app.agent import triage_complaint
from app.models import Complaint, ComplaintCreate
from app.storage import (
    create_complaint as db_create_complaint,
    get_complaint,
    init_db,
    list_complaints,
    update_complaint,
)

app = FastAPI(
    title="CampusFix",
    description="AI-powered campus complaint resolution system.",
    version="0.1.0",
)

# Allow requests from the dashboard (different port / origin during development)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def on_startup() -> None:
    """Ensure the database and tables exist when the app starts."""
    init_db()


# ── Health ────────────────────────────────────────────────────────────────


@app.get("/health")
def health_check() -> dict:
    """Health-check endpoint — confirms the server is running."""
    return {"status": "ok"}


# ── Dashboard ─────────────────────────────────────────────────────────────


@app.get("/")
def dashboard() -> FileResponse:
    """Serve the single-page dashboard UI."""
    index = Path(__file__).resolve().parent.parent / "static" / "index.html"
    return FileResponse(index)


# ── Submit page ──────────────────────────────────────────────────────────


@app.get("/submit")
def submit_page() -> FileResponse:
    """Serve the public complaint submission form."""
    page = Path(__file__).resolve().parent.parent / "static" / "submit.html"
    return FileResponse(page)


# ── Create & triage a complaint ──────────────────────────────────────────


@app.post("/complaints", response_model=Complaint, status_code=201)
def create_complaint_endpoint(body: ComplaintCreate) -> Complaint:
    """
    Accept a raw complaint, create a DB record, run the triage agent, and
    return the enriched complaint with category, urgency, action, and
    reasoning trail.
    """
    # 1. Create a pending complaint in the database
    complaint = db_create_complaint(body.text)
    cid = complaint.id

    # 2. Run the triage agent against this complaint
    result = triage_complaint(complaint_text=body.text, complaint_id=cid)

    # 3. Persist the agent's results back to the DB
    reasoning_log_json = json.dumps(result.get("reasoning_log", []), indent=2)

    is_clarification = str(result.get("action_taken", "")).startswith("needs_clarification")
    update_complaint(
        cid,
        category=result.get("category"),
        urgency=result.get("urgency"),
        action_taken=result.get("action_taken"),
        reasoning_log=reasoning_log_json,
        status="needs_clarification" if is_clarification else "done",
    )

    # 4. Return the enriched complaint
    updated = get_complaint(cid)
    if updated is None:
        raise HTTPException(status_code=500, detail="Complaint vanished after triage.")
    return updated


# ── List all complaints ──────────────────────────────────────────────────


@app.get("/complaints", response_model=list[Complaint])
def list_complaints_endpoint() -> list[Complaint]:
    """Return all complaints, most recent first."""
    return list_complaints()


# ── Get single complaint ─────────────────────────────────────────────────


@app.get("/complaints/{complaint_id}", response_model=Complaint)
def get_complaint_endpoint(complaint_id: str) -> Complaint:
    """Return a single complaint with its full reasoning trail."""
    complaint = get_complaint(complaint_id)
    if complaint is None:
        raise HTTPException(
            status_code=404, detail=f"Complaint '{complaint_id}' not found."
        )
    return complaint
