# CampusFix — Application Flow

> AI-powered campus complaint resolution system built with FastAPI, SQLite, and OpenRouter (LLM agent).

---

## Table of Contents

1. [Architecture Overview](#1-architecture-overview)
2. [Data Model](#2-data-model)
3. [API Endpoints](#3-api-endpoints)
4. [Agent Triage Flow](#4-agent-triage-flow)
5. [Clarification Flow](#5-clarification-flow)
6. [Frontend Flow](#6-frontend-flow)
7. [Live Test Results](#7-live-test-results)

---

## 1. Architecture Overview

```
┌─────────────┐     ┌──────────────────────────────────────┐     ┌──────────────┐
│   Browser   │────▶│         FastAPI (uvicorn)             │────▶│   SQLite DB  │
│  (Dashboard │     │                                      │     │  campusfix.db│
│   / Submit) │     │  ┌────────────────────────────────┐  │     └──────────────┘
└─────────────┘     │  │        app/main.py             │  │
                    │  │  Routes: /, /submit, /health,   │  │     ┌──────────────┐
                    │  │  POST/GET /complaints           │  │────▶│  OpenRouter  │
                    │  └────────────┬───────────────────┘  │     │   (LLM API)  │
                    │               │                      │     └──────────────┘
                    │  ┌────────────▼───────────────────┐  │
                    │  │       app/agent.py              │  │
                    │  │  triage_complaint()             │  │
                    │  │  Tool-calling loop              │  │
                    │  └────────────┬───────────────────┘  │
                    │               │                      │
                    │  ┌────────────▼───────────────────┐  │
                    │  │       app/tools.py              │  │
                    │  │  lookup_knowledge_base()        │  │
                    │  │  check_department_availability()│  │
                    │  │  draft_routing_ticket()         │  │
                    │  │  ask_clarification()            │  │
                    │  └────────────────────────────────┘  │
                    │                                      │
                    │  ┌────────────────────────────────┐  │
                    │  │   app/storage.py               │  │
                    │  │   CRUD: create/get/list/update │  │
                    │  └────────────────────────────────┘  │
                    └──────────────────────────────────────┘
```

### Tech Stack

| Layer | Technology | Role |
|-------|-----------|------|
| **Framework** | FastAPI (Python) | REST API server |
| **Database** | SQLite (via `sqlite3`) | Persistent storage, zero setup |
| **LLM** | OpenRouter API | AI agent for complaint triage |
| **Frontend** | Vanilla HTML + CSS + JS | Dashboard & submission form |
| **Server** | Uvicorn | ASGI server |

### File Layout

```
app/
├── __init__.py
├── main.py          # FastAPI app: routes, CORS, startup
├── agent.py         # LLM orchestration: tool-calling loop
├── tools.py         # Tool implementations (4 tools)
├── storage.py       # SQLite CRUD operations
├── models.py        # Pydantic models & enums
data/
├── campusfix.db     # SQLite database (auto-created)
├── seed_complaints.json
├── knowledge_base.json
├── department_availability.json
static/
├── index.html       # Live dashboard (auto-polling table)
├── submit.html      # Complaint submission form
```

---

## 2. Data Model

### `Complaint` Entity

| Field | Type | Description |
|-------|------|-------------|
| `id` | `str` (UUID hex) | Unique identifier, auto-generated |
| `raw_text` | `str` | Original complaint text |
| `category` | `str` or null | `electrical`, `plumbing`, `it_network`, `structural`, `other` |
| `urgency` | `str` or null | `critical`, `high`, `medium`, `low` |
| `action_taken` | `str` or null | `routed`, `escalated`, `auto_resolved`, `flagged_for_review`, or `needs_clarification: {question}` |
| `reasoning_log` | `str` (JSON) or null | Complete step-by-step agent reasoning trail |
| `status` | `str` | `pending` → `needs_clarification` or `done` |
| `created_at` | `datetime` (ISO 8601) | Timestamp of creation |

### Status Lifecycle

```
pending ──▶ done                     (normal triage)
pending ──▶ needs_clarification      (vague complaint → clarification requested)
```

---

## 3. API Endpoints

### `GET /health`
Health check. Returns `{"status": "ok"}`.

### `POST /complaints`
Submit a new complaint. The AI agent triages it and returns the enriched record.

**Request:**
```json
{"text": "The toilet in dorm 3B has been overflowing for 2 hours, water everywhere"}
```

**Response (HTTP 201):**
```json
{
  "id": "04bcd54638494c44b2b3d95463c7de17",
  "raw_text": "The toilet in dorm 3B has been overflowing for 2 hours...",
  "category": "plumbing",
  "urgency": "high",
  "action_taken": "routed",
  "reasoning_log": "[{\"step\": \"model_response\", \"content\": \"...\"}, ...]",
  "status": "done",
  "created_at": "2026-06-30T...Z"
}
```

**Clarification Response (HTTP 201):**
```json
{
  "id": "...",
  "raw_text": "something is wrong in my dorm room",
  "category": null,
  "urgency": null,
  "action_taken": "needs_clarification: Could you please describe specifically what is wrong...",
  "status": "needs_clarification",
  "created_at": "2026-06-30T...Z"
}
```

### `GET /complaints`
Returns all complaints, newest first.

### `GET /complaints/{id}`
Returns a single complaint with its full `reasoning_log`.

### `GET /`
Serves the live dashboard (`static/index.html`).

### `GET /submit`
Serves the complaint submission form (`static/submit.html`).

---

## 4. Agent Triage Flow

This is the core of CampusFix. The flow uses an **OpenAI-compatible tool-calling loop** via OpenRouter.

### Step-by-step

```
User submits complaint
        │
        ▼
┌───────────────────────┐
│  1. Create DB record  │  status = "pending"
│  (storage.py)         │
└──────────┬────────────┘
           │
           ▼
┌───────────────────────┐
│  2. Build system      │  system prompt + complaint ID + complaint text
│     prompt + messages │
└──────────┬────────────┘
           │
           ▼
┌───────────────────────────────────────────┐
│  3. Tool-calling loop (up to 12 iters)    │
│                                           │
│  ┌──────────┐    ┌──────────────────┐     │
│  │ Call LLM │───▶│ Parse tool_calls │     │
│  └────┬─────┘    └────────┬─────────┘     │
│       │                   │               │
│       │            ┌──────▼──────────┐    │
│       │            │ Dispatch to     │    │
│       │            │ app/tools.py    │    │
│       │            └──────┬──────────┘    │
│       │                   │               │
│       │            ┌──────▼──────────┐    │
│       └────────────│ Append result   │    │
│                    │ to messages     │    │
│                    └─────────────────┘    │
│                                           │
│  Tools available:                         │
│  ├── lookup_knowledge_base(query)         │
│  ├── check_department_availability(dept)  │
│  ├── draft_routing_ticket(id,category,    │
│  │                         urgency,summ)  │
│  ├── ask_clarification(id, question)      │
│  └── submit_final_triage(...) ◀── exits   │
└───────────────────────────────────────────┘
           │
           ▼
┌───────────────────────┐
│  4. Persist results   │  status = "done" or "needs_clarification"
│  to DB                │  category, urgency, action_taken, reasoning_log
└──────────┬────────────┘
           │
           ▼
┌───────────────────────┐
│  5. Return enriched   │  Full Complaint record with reasoning trail
│     complaint         │
└───────────────────────┘
```

### Tool Descriptions

| Tool | Purpose | When the agent uses it |
|------|---------|----------------------|
| `lookup_knowledge_base` | Search FAQ / policies | Needs info on procedures, common fixes |
| `check_department_availability` | Check if a dept is free | Deciding whether to route or escalate |
| `draft_routing_ticket` | Assign to department | After determining category & urgency |
| `ask_clarification` | Request more info | Complaint is too vague to classify |
| `submit_final_triage` | Submit final verdict | Ready to finalise (exits the loop) |

### System Prompt Design

The LLM receives:
1. **System prompt** — describes categories, urgency levels, rules, and all 5 tools
2. **Complaint ID** — injected into the system prompt for use in `draft_routing_ticket` and `ask_clarification`
3. **User prompt** — the raw complaint text

### Real Example (from live test)

For `"The toilet in dorm 3B has been overflowing for 2 hours, water everywhere"`, the agent:

1. **Iteration 1** → Called `draft_routing_ticket` (first attempt failed due to an argument mismatch, caught gracefully)
2. **Iteration 2** → Re-attempted `draft_routing_ticket` successfully → category: `plumbing`, urgency: `high`, routed to plumbing department
3. **Iteration 3** → Called `submit_final_triage` with explanation → triage concluded

**Result:** Category `plumbing`, Urgency `high`, Action `routed`, Status `done`.

---

## 5. Clarification Flow

When a complaint is too vague (e.g., `"something is wrong in my dorm room"`), the agent calls `ask_clarification` instead of guessing.

```
┌─────────────────────────────────────────────────────┐
│  Agent receives vague complaint                     │
│  e.g. "something is wrong in my dorm room"          │
└──────────────────────┬──────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────┐
│  Agent calls ask_clarification(complaint_id,        │
│   "Could you describe specifically what is wrong?   │
│    Electrical, plumbing, internet, structural...?") │
└──────────────────────┬──────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────┐
│  tools.py writes to DB:                             │
│  • status → "needs_clarification"                    │
│  • action_taken → "needs_clarification: {...question}"│
└──────────────────────┬──────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────┐
│  POST /complaints returns:                          │
│  • category: null, urgency: null                    │
│  • action_taken: "needs_clarification: ...question"│
│  • status: "needs_clarification"                    │
└─────────────────────────────────────────────────────┘
```

**Real example** (from live test):
- Input: `"something is wrong in my dorm room"`
- Agent's question: *"Could you please describe specifically what is wrong in your dorm room? For example: Is it an electrical issue (lights, outlets, sparking), plumbing problem (leaking, clogged drain, toilet), internet/Wi-Fi issue, structural problem (door, window, ceiling), or something else? Also, is there any immediate safety concern?"*
- The question is stored in `action_taken` so the dashboard displays it directly.

---

## 6. Frontend Flow

### Submission Form (`/submit`)

```
┌─────────────────────────────────────────────────────┐
│               Submission Flow                        │
│                                                      │
│  ┌─────────────┐      ┌─────────────────────┐       │
│  │ Form view   │─────▶│ Loading spinner     │       │
│  │ (textarea)  │      │ "Analysing your     │       │
│  │             │      │  complaint..."      │       │
│  └─────────────┘      └──────────┬──────────┘       │
│                                   │                  │
│                          ┌────────▼─────────┐        │
│                    ┌─────│ Result card       │────┐  │
│                    │     │ (tags + reasoning)│    │  │
│                    │     └───────────────────┘    │  │
│                    │                              │  │
│              ┌─────▼──────┐              ┌───────▼┐│
│              │ Error card │              │ Clarif. ││
│              │ (retry)    │              │ (question)│
│              └────────────┘              └─────────┘│
│                                                      │
│  At any point: "Submit another" → back to form       │
│                "View Dashboard" → navigate to /      │
└─────────────────────────────────────────────────────┘
```

**Key interactions:**
- Character counter (2000 char max)
- Enter to submit, Shift+Enter for newlines
- Loading spinner during 15–40s agent processing
- Result shows colored tags: category, urgency, action, status
- Error state with retry button
- Clarification questions displayed inline

### Live Dashboard (`/`)

```
┌─────────────────────────────────────────────────────┐
│               Dashboard Flow                         │
│                                                      │
│  ┌──────────┐    ┌──────────────┐    ┌──────────┐  │
│  │ Poll API │───▶│ Filter data  │───▶│ Render   │  │
│  │ every 3s │    │ (client-side)│    │ table    │  │
│  └──────────┘    └──────────────┘    └────┬─────┘  │
│                                            │        │
│  ┌─────────────────────────────────────────▼─────┐  │
│  │               Table Rows                      │  │
│  │                                                │  │
│  │  [▶] Toilet in dorm 3B...  plumbing  HIGH ... │  │
│  │       ↓ click to expand                       │  │
│  │  ┌──────────────────────────────────────┐     │  │
│  │  │ 💬 MODEL RESPONSE                     │     │  │
│  │  │     "This is a plumbing issue..."     │     │  │
│  │  │ 🔧 DRAFT_ROUTING_TICKET               │     │  │
│  │  │     {"category": "plumbing", ...}     │     │  │
│  │  │ 📦 DRAFT_ROUTING_TICKET               │     │  │
│  │  │     {"ticket_id": "...", ...}         │     │  │
│  │  └──────────────────────────────────────┘     │  │
│  └────────────────────────────────────────────────┘  │
│                                                      │
│  Stats bar: Total | Critical | Pending | Done        │
│  Filter bar: Category | Urgency | Status dropdowns   │
│  Connection indicator: green/red dot + timestamp     │
│  Manual refresh button                                │
└─────────────────────────────────────────────────────┘
```

**Key interactions:**
- Auto-polling every 3 seconds (new complaints appear live)
- Color-coded urgency badges: 🔴 critical, 🟠 high, 🟡 medium, 🟢 low
- Click row to expand → reasoning trail with formatted steps
- Filters apply to cached data (no extra API calls)
- Filter indicator shows "X of Y shown"
- Connection status dot (green/red)
- Manual refresh button with spin animation

---

## 7. Live Test Results

The following tests were run on a fresh database on **June 30, 2026** using the `openrouter/free` model.

### Test 1: Submit Specific Complaint

| Attribute | Value |
|-----------|-------|
| **Endpoint** | `POST /complaints` |
| **Input** | `"The toilet in dorm 3B has been overflowing for 2 hours, water everywhere"` |
| **Status** | ✅ **HTTP 201** |
| **Category** | `plumbing` |
| **Urgency** | `high` |
| **Action Taken** | `routed` |
| **Status** | `done` |
| **Reasoning Log** | ✅ 3 iterations with tool calls |

### Test 2: Submit Vague Complaint (Clarification)

| Attribute | Value |
|-----------|-------|
| **Endpoint** | `POST /complaints` |
| **Input** | `"something is wrong in my dorm room"` |
| **Status** | ✅ **HTTP 201** |
| **Action Taken** | `needs_clarification: Could you please describe specifically what is wrong in your dorm room? For example: Is it an electrical issue (lights, outlets, sparking), plumbing problem (leaking, clogged drain, toilet), internet/Wi-Fi issue, structural problem (door, window, ceiling), or something else? Also, is there any immediate safety concern?` |
| **Status** | `needs_clarification` |

### Test 3: List Complaints

| Attribute | Value |
|-----------|-------|
| **Endpoint** | `GET /complaints` |
| **Status** | ✅ **HTTP 200** |
| **Count** | 2 complaints returned (newest first) |
| **Fields** | All fields present: `id`, `raw_text`, `category`, `urgency`, `action_taken`, `reasoning_log`, `status`, `created_at` |

### Test 4: Get Single Complaint

| Attribute | Value |
|-----------|-------|
| **Endpoint** | `GET /complaints/{id}` |
| **Status** | ✅ **HTTP 200** |
| **Reasoning Log** | Full JSON string with tool call sequence |

### Test 5 & 6: Frontend Pages

| Page | Status | Size |
|------|--------|------|
| Dashboard (`/`) | ✅ HTTP 200 | 23.6 KB |
| Submit Form (`/submit`) | ✅ HTTP 200 | 13.8 KB |

### Known Limitation

The **OpenRouter free tier** models are frequently rate-limited. If you encounter 500 errors during `POST /complaints`, try:
- Using `openrouter/free` as the model (auto-routes to available models)
- Adding a personal OpenRouter API key (Settings → Integrations)
- Retrying after 30–60 seconds

---

## Running the App

```bash
# 1. Clone & enter
cd campusfix

# 2. Create virtual environment
python -m venv .venv && source .venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Set API key
echo 'OPENROUTER_API_KEY=sk-or-v1-...' > .env

# 5. Start the server
uvicorn app.main:app --reload
# → http://localhost:8000

# 6. Submit a complaint
curl -X POST http://localhost:8000/complaints \
  -H 'Content-Type: application/json' \
  -d '{"text": "The power outlet in my dorm is sparking"}'

# 7. Open dashboard
open http://localhost:8000
```
