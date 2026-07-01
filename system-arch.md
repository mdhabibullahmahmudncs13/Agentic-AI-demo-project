# CampusFix — System Architecture

This document explains how CampusFix works, step by step, in plain language. The goal of the system is simple: a student types in a complaint, and an AI agent reads it, figures out what kind of problem it is, decides what to do about it, actually does something about it using real tools, and writes down its reasoning so a human can check its work later.

---

## 1. The big picture

CampusFix is not a chain of hardcoded rules like "if the word 'fire' appears, mark it critical." Instead, a single call to an LLM (Claude) does the thinking. Around that one reasoning step, we build a small amount of plumbing: a way to receive complaints, a few tools the agent is allowed to use, a place to store what happened, and a dashboard to view it all.

Think of it in four stages:

1. **Get the complaint in** — someone submits a complaint (from the seed dataset, or live during the demo).
2. **Let the agent think** — Claude reads the complaint and decides its category, urgency, and what action it needs.
3. **Let the agent act** — Claude calls a real tool to actually do something (look up an FAQ answer, draft a routing ticket, or check if a department is available).
4. **Record and display** — everything the agent decided and did gets logged, and a dashboard shows the current status of all complaints.

---

## 2. Diagram

```mermaid
flowchart TD
    A["Complaint input<br/>Seed data or live"] --> B["Ingestion API<br/>FastAPI endpoint"]
    B --> C["Triage agent<br/>Claude, tool calling"]
    C -->|picks a tool| D["KB lookup tool<br/>FAQ answers"]
    C -->|picks a tool| E["Routing tool<br/>Drafts ticket/email"]
    C -->|picks a tool| F["Availability tool<br/>Mock dept API"]
    D --> G["Reasoning + action log<br/>Audit trail"]
    E --> G
    F --> G
    G --> H["Dashboard<br/>Live status view"]
    G --> I[("Storage layer<br/>SQLite / JSON")]
    H --> I
```

---

## 3. Step-by-step walkthrough

### Step 1 — Complaint input

This is just the raw text of a complaint. It can come from two places:
- The **seed dataset**: 10 sample complaints you write yourself ahead of time, covering electrical, plumbing, IT/network, structural, and "other" categories, at different urgency levels.
- A **live complaint** typed in during judging — something the agent has never seen before.

Either way, the complaint is just a string of text, the same way a student would type it into a complaint form.

### Step 2 — Ingestion API

This is a small FastAPI backend with one main endpoint, something like `POST /complaints`. When a complaint comes in, this endpoint:
- Assigns it a unique ID.
- Saves the raw text to storage.
- Hands it off to the triage agent.

This layer doesn't do any "thinking" — it's just the front door that receives complaints and passes them along. Keeping it dumb on purpose is what makes the system easy to reason about and debug.

### Step 3 — Triage agent (the core of the system)

This is where the actual intelligence lives. The complaint text is sent to Claude along with:
- A **system prompt** explaining the categories (electrical, plumbing, IT/network, structural, other) and urgency levels (critical, high, medium, low).
- A list of **tools** the agent is allowed to call (explained in Step 4).

Claude reads the complaint and reasons about it — no keyword matching, no `if "leak" in text` logic anywhere in the code. The reasoning itself happens inside the model. Based on what it decides, Claude picks one of the available tools to call next. This is what "tool calling" means: instead of just replying with text, the model can say "call this function with these arguments," and your code executes that function and returns the result back to the model.

### Step 4 — Action tools

These are the "hands" of the agent — the real things it's allowed to do. Three tools cover the requirements:

- **Knowledge base lookup tool**: checks a local JSON file of FAQ-style answers (e.g. "how do I reset the Wi-Fi router") and returns a ready-made answer if the complaint matches something simple and resolvable without escalation.
- **Routing tool**: drafts a ticket or email addressed to the right department (electrical, plumbing, IT, structural) and saves it to the database. This is the "escalate" action.
- **Availability tool**: checks a mock "department availability" API to see whether the relevant team is currently free, which can influence whether the agent escalates immediately or queues the complaint.

The agent decides *which* of these to call (or whether to ask a clarifying question instead, if the complaint is too vague — this is the optional stretch goal). Your code never decides this for it; Claude does, based on its own reasoning.

### Step 5 — Reasoning + action log

After the agent finishes (it might call more than one tool before it's done), everything that happened gets written down as a structured record:
- What category and urgency the agent assigned.
- Which tool(s) it called, and with what input.
- What each tool returned.
- The agent's final explanation, in its own words, of why it made these decisions.

This is the **audit trail**. It's what lets a human supervisor look at any complaint afterward and understand exactly what the agent did and why — instead of just seeing a final answer with no explanation.

### Step 6 — Dashboard

A simple frontend (can be as basic as a single page that polls the database every few seconds) shows:
- A list of complaints with their current status (auto-resolved, escalated, flagged for review).
- The category and urgency the agent assigned.
- A way to click into any complaint and see its full reasoning trail from Step 5.

This is also what makes the **live demo** work well — when a judge submits a new complaint, the dashboard updates in real time and shows the agent's thinking as it happens.

### Storage layer (running underneath everything)

A lightweight database (SQLite is enough — no need for anything heavier) holds three things:
- The complaints themselves and their current status.
- The local knowledge base / FAQ file used by the lookup tool.
- The mock department availability data used by the availability tool.

Nothing here needs to be fancy. The point of the project is the agent's reasoning, not the database design.

---

## 4. Why it's built this way

- **One reasoning step, not a pipeline of rules** — satisfies the core constraint that classification can't be hardcoded if/else logic.
- **Tools are simple and separate from the agent's reasoning** — the agent decides *what* to do, the tools just *do* it. This separation makes it easy to add more tools later without touching the agent's logic.
- **Everything is logged by default** — auditability isn't bolted on at the end, it falls out naturally from saving the agent's tool calls and final response.
- **The dashboard reads from the same storage the agent writes to** — no separate sync process needed, which keeps the live demo simple and reliable.

---

## 5. Optional stretch goals, if time allows

- **Clarifying questions**: add a fourth tool, `ask_clarification`, that the agent can call instead of taking action when a complaint is too vague. The agent decides when to use it — you don't gate this manually in code.
- **Multi-agent setup**: once the single-agent version works end-to-end, a second Claude call can take the triage agent's decision and write a more polished final email or ticket message, separating "deciding" from "writing."
