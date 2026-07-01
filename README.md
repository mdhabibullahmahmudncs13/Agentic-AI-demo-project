# CampusFix 🏫

**AI-powered campus complaint triage.** Submit a maintenance complaint in plain English, and an LLM agent classifies it by category and urgency, routes it to the right department, and explains its reasoning — all in seconds.

## The problem

Students report issues (sparking outlets, broken Wi-Fi, overflowing toilets) through fragmented channels. A human dispatcher must read each one, decide which department it belongs to, and prioritise it. This doesn't scale.

CampusFix replaces that human triage step with an AI agent that:

- Reads the complaint and **reasons about what it is** (not keyword matching)
- Assigns a **category** (electrical, plumbing, IT/network, structural, other)
- Assigns an **urgency level** (critical → low)
- **Routes it** to the appropriate campus department
- Logs its **full reasoning trail** so a human can audit every decision
- **Asks for clarification** when a complaint is too vague

## Tech stack

| Layer | Choice | Why |
|-------|--------|-----|
| **API** | [FastAPI](https://fastapi.tiangolo.com/) | Lightweight, async-ready, auto-docs at `/docs` |
| **Storage** | SQLite (built-in `sqlite3`) | Zero setup — single file, no server needed |
| **Agent** | OpenAI SDK → [OpenRouter](https://openrouter.ai/) | Model-agnostic; swap models via env var |
| **Dashboard** | Vanilla HTML + CSS + JS | Single static page, served by FastAPI, no build step |
| **Default model** | `openai/gpt-oss-120b:free` | Free tier on OpenRouter |

## Project structure

```
campusfix/
├── app/
│   ├── __init__.py          # Package marker
│   ├── main.py              # FastAPI routes: health, complaints, dashboard
│   ├── agent.py             # LLM tool-calling loop (triage_complaint)
│   ├── tools.py             # Agent tools (knowledge base, routing, availability, clarification)
│   ├── models.py            # Pydantic models (Complaint, ComplaintCreate)
│   └── storage.py           # SQLite CRUD layer
├── data/
│   ├── knowledge_base.json  # 8 FAQ entries the agent can consult
│   ├── department_availability.json  # Mock department schedules
│   └── seed_complaints.json # 10 realistic sample complaints
├── static/
│   └── index.html           # Live dashboard UI
├── .env.example
├── requirements.txt
└── README.md
```

## Setup (under 5 minutes)

### 1. Clone and enter the project

```bash
git clone https://github.com/mdhabibullahmahmudncs13/Agentic-AI-demo-project.git campusfix
cd campusfix
```

### 2. Create a virtual environment and install dependencies

```bash
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 3. Set your OpenRouter API key

Copy the env template and add your key:

```bash
cp .env.example .env
```

Edit `.env` and paste your key from [openrouter.ai/keys](https://openrouter.ai/keys):

```
OPENROUTER_API_KEY=sk-or-v1-your-key-here
```

> **Optional:** Change the model with `OPENROUTER_MODEL=anthropic/claude-sonnet-4.6` (or any [OpenRouter model](https://openrouter.ai/models)).

### 4. Start the server

```bash
uvicorn app.main:app --reload
```

Open **[http://localhost:8000](http://localhost:8000)** — you should see the dashboard (empty) and the API docs at [/docs](http://localhost:8000/docs).

## Running the demo

### Seed 10 sample complaints

In a second terminal:

```bash
source .venv/bin/activate
python seed_all.py
```

This POSTs all 10 seed complaints through the API. The agent triages each one. Watch them appear live on the dashboard at [http://localhost:8000](http://localhost:8000).

### Submit a single complaint

```bash
curl -X POST http://localhost:8000/complaints \
  -H "Content-Type: application/json" \
  -d '{"text": "The elevator in North Hall is making a grinding noise"}'
```

Returns the triaged complaint with category, urgency, action, and full reasoning trail.

### Test a vague complaint

```bash
python test_clarification.py
```

The agent should ask for clarification instead of guessing.

### Explore the API

| Method | Route | Description |
|--------|-------|-------------|
| `GET` | `/health` | Health check |
| `POST` | `/complaints` | Submit and triage a complaint |
| `GET` | `/complaints` | List all complaints (newest first) |
| `GET` | `/complaints/{id}` | Get a single complaint |

## Architecture

```
┌──────────┐     POST /complaints     ┌────────────┐
│  Client  │ ──────────────────────▶  │  FastAPI   │
│ (curl /  │                          │  (main.py) │
│  web UI) │ ◀──────────────────────  │            │
└──────────┘     JSON response        └─────┬──────┘
                                            │
                                    ┌───────▼───────┐
                                    │   SQLite DB   │
                                    │  (storage.py) │
                                    └───────────────┘
                                            │
                                    ┌───────▼──────────┐
                                    │   triage_agent   │
                                    │   (agent.py)     │
                                    │                  │
                                    │  ┌────────────┐  │
                                    │  │  OpenRouter │  │
                                    │  │   (LLM)    │  │
                                    │  └─────┬──────┘  │
                                    │        │         │
                                    │  ┌─────▼──────┐  │
                                    │  │   tools    │  │
                                    │  │ (tools.py) │  │
                                    │  └────────────┘  │
                                    └──────────────────┘
```

The agent operates as a **tool-calling loop**:

1. FastAPI receives a complaint → creates a DB record with status `pending`
2. Calls `triage_complaint()` → sends the text + tool definitions to the LLM
3. The LLM **reasons** about the complaint and decides which tools to call
4. Each tool result is fed back to the LLM for continued reasoning
5. When ready, the LLM calls `submit_final_triage` with category, urgency, and action
6. The result is persisted to the DB; status becomes `done` (or `needs_clarification`)

### Agent tools

| Tool | What it does |
|------|-------------|
| `lookup_knowledge_base` | Search 8 FAQ entries for self-help answers |
| `check_department_availability` | Check if a department is free (mock data) |
| `draft_routing_ticket` | Assign complaint to a department with urgency |
| `ask_clarification` | Flag a vague complaint and ask for more info |
| `submit_final_triage` | Submit the final verdict (internal) |

### Why SQLite (not SQLModel/ORM)?

Single-table schema, zero dependencies, transparent SQL. Easy to swap for Postgres later.
