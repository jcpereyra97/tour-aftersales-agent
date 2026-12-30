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
| Flexible | 100% up to 24 h before; then the late refund | Free up to 24 h before |
| Standard | 100% up to 7 days before; 50% up to 48 h; then the late refund | 10% fee up to 48 h before |
| Non-refundable | 0% | 20% fee up to 72 h before |

The late refund is 100% minus the no-show charge of the booking (see D11).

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

### D10. Boundaries and rounding
Deadlines are inclusive: exactly 48 h before still counts. Half cents round in the customer's favor.
- **Why:** boundary cases have one defined answer, and doubts favor the customer.
- **Gives up:** at most one cent per calculation.

### D11. No-show charge
Every booking is prepaid and stores a no-show charge as a percentage of the price: 50 or 100 for Flexible and Standard, always 100 for Non-refundable. It is separate from the cancellation policy and applies per passenger.
- A no-show gets back the price minus the charge. Date changes are no longer possible, because every deadline in D6 has passed.
- Cancelling late never costs more than not showing up, so the late refund in D6 uses the same charge.
- If the operator cancelled the departure, D3 applies and there is no charge.
- **Why:** without the second rule, a customer with a 50% charge would do better by not telling the agency.
- **Gives up:** bookings paid on the day, which would need balances and collections.

## Open

None.
