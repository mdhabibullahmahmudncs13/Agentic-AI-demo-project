# CampusFix — Stage-by-Stage Build Prompt (OpenRouter Edition)

How to use this file: copy one stage at a time into Claude Code (or paste the whole file as context and say "let's start with Stage 1"). Each stage is meant to leave you with something that actually runs, so you understand what was built before moving to the next one — don't skip ahead even if it feels slow.

Model note: OpenRouter lets you swap models by just changing a string (e.g. `anthropic/claude-sonnet-4.6`, `openai/gpt-4o`, `google/gemini-2.5-pro`). Pick one that supports tool/function calling — that's a hard requirement for this project, not all OpenRouter models do.

---

## Stage 0 — Project skeleton

```
Set up a fresh Python project called campusfix.

Requirements:
- Use FastAPI for the backend.
- Use SQLite for storage (via the built-in sqlite3 module or SQLModel, your choice — explain why).
- Use the `openai` Python SDK pointed at OpenRouter's base URL (https://openrouter.ai/api/v1), since OpenRouter is OpenAI-compatible. Read the API key from an environment variable OPENROUTER_API_KEY.
- Create a requirements.txt or pyproject.toml.
- Create the folder structure: app/main.py, app/agent.py, app/tools.py, app/storage.py, app/models.py, data/ (for the knowledge base and seed complaints), .env.example.
- Add a single FastAPI route GET /health that returns {"status": "ok"} so I can confirm the server runs.

Do not build the agent logic yet — just the skeleton. Explain each file's purpose in a short comment at the top.
```

**Checkpoint before moving on:** run the server, hit `/health`, confirm you understand what each file is for.

---

## Stage 1 — Storage layer

```
Build app/storage.py and app/models.py for the campusfix project.

I need a SQLite table called `complaints` with these columns:
- id (string, unique)
- raw_text (string)
- category (string, nullable until triaged)
- urgency (string, nullable until triaged)
- action_taken (string, nullable — e.g. "auto_resolved", "escalated", "flagged_for_review")
- reasoning_log (text/JSON, nullable — stores the full reasoning trail)
- status (string — "pending", "in_progress", "done")
- created_at (timestamp)

Also create a function to initialize the database and tables if they don't exist, and basic CRUD functions: create_complaint(), update_complaint(), get_complaint(id), list_complaints().

Write a tiny test script that inserts a fake complaint, updates it, and prints it back out, so I can see the storage layer works in isolation before anything else touches it.
```

**Checkpoint:** run the test script, confirm a row appears and updates correctly. This is the foundation everything else writes to.

---

## Stage 2 — Knowledge base and mock data

```
Create two JSON files in the data/ folder for campusfix:

1. data/knowledge_base.json — at least 6 FAQ-style entries covering common low-urgency issues (e.g. "how do I reset the Wi-Fi router", "what do I do if my room AC is just blowing warm air", "who do I contact for a squeaky door"). Each entry should have a "topic", "keywords" (just for human reference, NOT used in code logic), and an "answer".

2. data/department_availability.json — mock current availability for departments: electrical, plumbing, it_network, structural, other. Each should have "available" (true/false) and "next_available_in_minutes" (a number) so the tool can return something useful even when a department is busy.

3. data/seed_complaints.json — write 10 realistic sample student complaints yourself, covering a mix of categories (electrical, plumbing, IT/network, structural, other) and urgency levels (critical, high, medium, low). Each should just be raw text, like a real complaint would look — no labels, since the agent will assign those.

Print out the seed complaints so I can read through them and sanity-check they're varied enough before the agent ever sees them.
```

**Checkpoint:** read through your 10 seed complaints. Do they actually span all five categories and all four urgency levels? If not, ask Claude Code to adjust before continuing — the agent's reasoning is only as good as the test data.

---

## Stage 3 — The tools (no agent yet)

```
Build app/tools.py for campusfix. I want three plain Python functions, fully independent of any LLM:

1. lookup_knowledge_base(query: str) -> dict
   Reads data/knowledge_base.json and returns the best-matching FAQ entry (or a "not found" result). Keep the matching simple for now (can be naive) — this is a tool the agent will call, not the agent itself.

2. draft_routing_ticket(category: str, urgency: str, summary: str) -> dict
   Builds a ticket object (department, urgency, a short drafted message) and saves it to the complaints table via storage.py. Returns the ticket.

3. check_department_availability(department: str) -> dict
   Reads data/department_availability.json and returns availability info for that department.

Write a small script that calls each function directly with fake arguments and prints the results, so I can confirm the tools work correctly BEFORE we ever let an LLM call them. This separation matters — if a tool is broken, I want to know that's the bug, not the agent's reasoning.
```

**Checkpoint:** run each tool function manually. Confirm all three behave correctly on their own. This is the most important checkpoint in the whole build — once the agent is calling these, bugs get much harder to isolate.

---

## Stage 4 — The triage agent (OpenRouter + tool calling)

```
Build app/agent.py for campusfix. This is the core reasoning step.

Use the `openai` Python SDK configured like this:

client = OpenAI(
    base_url="https://openrouter.ai/api/v1",
    api_key=os.environ["OPENROUTER_API_KEY"],
)

Use model "anthropic/claude-sonnet-4.6" by default, but read the model name from an OPENROUTER_MODEL environment variable so I can swap models easily.

Write a system prompt that explains:
- The five categories: electrical, plumbing, IT/network, structural, other.
- The four urgency levels: critical, high, medium, low.
- That the agent must NOT use hardcoded keyword rules — it should reason about each complaint on its own.
- That it has three tools available and should decide which one(s) to call based on its own judgment.

Define the three tools from Stage 3 as OpenAI-style function/tool schemas (name, description, parameters as JSON schema) so the model can call them.

Write a function triage_complaint(complaint_text: str) -> dict that:
1. Sends the complaint to the model with the tool definitions.
2. If the model requests a tool call, actually execute the corresponding Python function from tools.py, and send the result back to the model so it can continue reasoning.
3. Loops until the model gives a final answer (no more tool calls).
4. Returns a structured result: category, urgency, action_taken, and the full reasoning trail (every tool call, its arguments, its result, and the model's final explanation in its own words).

Do not wire this into the FastAPI server yet. Write a standalone test script that feeds it ONE complaint from the seed data and prints the full reasoning trail step by step, so I can see exactly how the agent thinks before connecting anything else.
```

**Checkpoint:** this is the heart of the project. Run the test script on 2–3 different seed complaints (a critical one and a trivial one). Read the reasoning trail line by line. Does the agent's logic actually make sense? If the model is calling the wrong tools or skipping reasoning steps, fix the system prompt here before moving on — everything downstream depends on this working well.

---

## Stage 5 — Wire the agent into the API

```
Update app/main.py for campusfix to add:

POST /complaints
  - Accepts {"text": "..."} in the request body.
  - Creates a new complaint row in storage with status "pending".
  - Calls triage_complaint() from agent.py.
  - Updates the complaint row with category, urgency, action_taken, reasoning_log, and status "done".
  - Returns the full complaint record, including the reasoning trail.

GET /complaints
  - Returns all complaints, most recent first.

GET /complaints/{id}
  - Returns a single complaint with its full reasoning trail.

Run the seed_complaints.json through this endpoint (write a small script using requests or httpx) so all 10 sample complaints are processed and stored. Print a summary table: complaint text (truncated), category, urgency, action.
```

**Checkpoint:** look at the summary table across all 10 complaints. Spot-check a few against what you'd expect a human to decide. This is also your dry run for the live demo — submitting a brand new complaint through this same endpoint is exactly what'll happen when a judge gives you one.

---

## Stage 6 — Dashboard

```
Build a minimal dashboard for campusfix. Use a single static HTML page with vanilla JS (or Streamlit if I'd rather avoid frontend code — ask me which I prefer) that:

- Polls GET /complaints every few seconds.
- Shows a table: complaint text, category, urgency, action_taken, status.
- Lets me click a row to expand and see the full reasoning_log (formatted readably, not raw JSON dump).
- Color-codes urgency (critical/high/medium/low) so it's scannable at a glance.

Serve it from FastAPI as a static file or a simple route. I want to be able to open one URL and watch a new complaint appear and update in real time when I submit it during a live demo.
```

**Checkpoint:** open the dashboard, submit a new complaint via the API (or a small form if you add one), and watch it update live. This is what you'll actually have open on screen during judging.

---

## Stage 7 — Clarifying questions (stretch goal)

```
Add a fourth tool to campusfix called ask_clarification(question: str) -> dict, which the agent can call instead of taking action when a complaint is too vague to confidently classify.

Update the system prompt in agent.py to mention this option explicitly. Update triage_complaint() so that if this tool is called, the complaint's status becomes "needs_clarification" and the question is stored, rather than forcing a category/urgency/action.

Test it with a deliberately vague complaint like "something's wrong in my room" and confirm the agent asks for clarification instead of guessing.
```

**Checkpoint:** confirm the agent only asks for clarification when genuinely ambiguous, not as a lazy default — if it's over-using this tool, tighten the system prompt's guidance on when to use it.

---

## Stage 8 — README and GitHub repo

```
Write a README.md for campusfix covering: project overview, the problem it solves, tech stack (FastAPI, SQLite, OpenRouter), setup instructions (cloning, installing dependencies, setting OPENROUTER_API_KEY), how to run the seed dataset, how to run the live demo, and a short note on the architecture (link to system-arch.md if I have one). Keep it scannable, not exhaustive — a judge should be able to get this running in under 5 minutes from the README alone.
```

**Checkpoint:** follow your own README from a clean clone/terminal. If you get stuck anywhere, that's exactly what a judge would hit too — fix it now.

---

## Notes for the build

- Resist the urge to write Stage 4 and Stage 5 at the same time — the agent's reasoning is the part that's actually being judged, so isolating it in its own test script (Stage 4) before it touches the API is what lets you debug it cleanly.
- If a tool call result looks wrong during Stage 4 testing, check Stage 3's standalone tests first — don't assume it's the LLM's fault until you've ruled out the tool itself.
- Keep `OPENROUTER_MODEL` as an env var the whole way through — if your first-choice model is flaky with tool calling, you want to swap it with a one-line change, not a code rewrite.
