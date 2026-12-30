# tour-aftersales-agent

After-sales agent for a **fictional** tour agency. A customer asks to cancel or change an excursion; the agent finds the booking, cites the applicable policy, gets the refund from deterministic code, proposes an action and waits for a human to approve it.

Portfolio project. The owner is also learning tool calling, agent loops and LangGraph, and must be able to defend every decision.

## Scope (v1)

1. Base: schema, seed data, policies, refund rules, tests. No LLM.
2. Agent: hand-written tool-calling loop on Gemini, traces, first 10-15 evals. CLI only. First publishable cut, with a short README.
3. Approval: FastAPI, human approval, persistent state. LangGraph migration is confirmed or dropped at the start of this stage.
4. Evals: about 25 cases, including ambiguous and malicious ones. Accuracy, cost, latency, and variance across runs.
5. Full README in English.

Out of scope for now: MCP server, UI, video, cross-conversation memory, model comparison, pgvector.

Current tasks: `docs/roadmap.md`. Do not start a later task or stage early.

## Design invariants

- The LLM never computes money, dates or eligibility. Domain code does, and returns the policy IDs it applied.
- The customer identity comes from the session, never from an argument chosen by the LLM.
- Nothing changes a booking except executing an approved proposal. Execution is atomic and idempotent.
- Domain code receives the current time as a parameter. It never reads the system clock.
- Money is integer USD cents. Datetimes are timezone-aware.

## Working rules

- Speak Spanish with the owner. Code, commits and docs are in English.
- The owner makes the design decisions. For important ones, show the options, what each one gives up and a recommendation, then wait for the answer.
- Record each decision and its reason in `docs/decisions.md`.
- Record real agent errors, their fix and before/after numbers in `docs/failures.md`. Never invent errors or metrics.
- Stage 2 agent loop: explain each part before writing it, and check that the owner understood it.
- Sessions last 1 hour. Each task ends with something working and its tests passing.
- All data is invented. No scraping, payments or real operators. Never use or request material from any employer, or from its clients or vendors.
- Secrets live in `.env`, never in git. Warn before running anything with a noticeable API cost.
- The README states that the project is fictional and was developed with Claude Code.

## Commands

Add each command here when the task that creates it is done.

- `uv sync`: install dependencies
- `docker compose up -d --wait`: start the database (needed by the tests)
- `uv run alembic upgrade head`: apply the migrations
- `uv run python -m tour_aftersales_agent.seed`: delete everything in the database and load the example data
- `uv run pytest`: run the tests
- `uv run ruff check`: lint
- `uv run ruff format`: format
