# Decisions

Each entry: what was decided, why, and what it gives up.

## Accepted

### D1. Refund rules in code, policies in Markdown
Policies have stable IDs. The calculator returns the IDs it applied, and a test checks that they exist.
- **Why:** rules stay testable and policies read naturally.
- **Gives up:** two places to maintain. The test catches missing IDs, not wording that contradicts the code.

### D2. One row per passenger
Each passenger has their own status and departure.
- **Why:** "cancel two of four and move the rest" needs to record who did what.
- **Gives up:** a simpler schema.

### D3. The cause of cancellation overrides the fare
If the operator cancels, the customer chooses a 100% refund or a free date change, even on a non-refundable fare.
- **Why:** the customer did not cause the cancellation.
- **Gives up:** the agent needs one more step to ask.

### D4. One proposal with several actions
A combined request is approved and executed as a whole, or not at all.
- **Why:** it avoids half-done requests, such as two passengers cancelled and no seats for the others.
- **Gives up:** partial approval.

### D5. Everything in the repo is in English
This includes policies and customer messages.
- **Why:** any reviewer can read the traces.
- **Gives up:** showing Spanish-language handling.

### D6. Fares

| Fare | Refund | Date change |
|---|---|---|
| Flexible | 100% up to 24 h before; then 0% | Free up to 24 h before |
| Standard | 100% up to 7 days before; 50% up to 48 h; then 0% | 10% fee up to 48 h before |
| Non-refundable | 0% | 20% fee up to 72 h before |

Date changes stay within the same tour and at the same price.

### D7. Stage 1 defaults
USD in integer cents; uv, pytest, ruff, SQLAlchemy 2, Alembic; MIT license; CI runs only tests without an LLM.

### D8. Idempotency belongs to the database
A unique key per execution prevents double refunds, starting in stage 1.
- **Why:** it must hold with or without an agent framework.

### D9. Refund deadlines are derived, not stored
The booking stores its fare and the terms version. Code derives the deadlines from the departure time, and the booking lookup returns them already computed.
- **Why:** Standard has two deadlines, and stored dates would have to be updated whenever the departure changes.
- **Gives up:** the deadline is not directly visible in the database.

## Open

### O1. No-show terms (before task 2)
The owner asked for a no-show rule. Proposed: a no-show is a passenger status, not a fare. It gives a 0% refund and no date change on every fare, unless the operator cancelled the departure.

### O3. Boundaries and rounding (before task 3)
Proposed: deadlines are inclusive (exactly 48 h before still counts), and half cents round in the customer's favor.
