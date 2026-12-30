# Decisions

Each entry: what was decided, why, and what it gives up.

## Accepted

### D1. General rules in code and Markdown, terms in the booking
Rules that apply to every booking are written in Markdown with stable IDs and implemented in code: operator cancellation (D3), boundaries and rounding (D10), no-show and late refund (D11), and the limits of a date change (D6) and of the refunds after it (D18). Percentages and deadlines belong to each booking (D9). The calculator returns the policy IDs and the booking term it applied, and a test checks that the IDs exist.
- **Why:** rules stay testable and policies read naturally, while each booking keeps its own conditions.
- **Gives up:** two places to maintain for the general rules. The test catches missing IDs, not wording that contradicts the code.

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

### D6. Fares are templates
A fare is a starting point for creating example bookings. The calculator never reads it; it reads the terms stored in the booking (D9).

| Template | Refund | Date change |
|---|---|---|
| Flexible | 100% up to 24 h before | Free up to 24 h before |
| Standard | 100% up to 7 days before; 50% up to 48 h | 10% fee up to 48 h before |
| Non-refundable | None | 20% fee up to 72 h before |

After the last refund deadline, or if there is none, the late refund applies: 100% minus the no-show charge of the booking (see D11).

Date changes stay within the same tour and at the same price.
- **Why:** terms are a property of each booking, so two bookings with the same fare may differ.
- **Gives up:** knowing the conditions from the fare name alone.

### D7. Stage 1 defaults
USD in integer cents; uv, pytest, ruff, SQLAlchemy 2, Alembic; MIT license; CI runs only tests without an LLM.

### D8. Idempotency belongs to the database
A unique key per execution prevents double refunds, starting in stage 1.
- **Why:** it must hold with or without an agent framework.

### D9. Each booking stores its own terms
The booking stores its refund tiers (percentage and hours before departure), its date change terms (fee and hours before departure) and its no-show charge. Code derives the actual deadlines from the departure time, and the booking lookup returns them already computed.
- **Why:** the customer is held to the terms they booked, even if the offer changes later. Hours stay valid when the departure changes; stored dates would not.
- **Rejected:** a fare plus a terms version, because bookings could not differ. Free text, because the LLM would have to interpret deadlines and amounts.
- **Gives up:** terms are data, so they must be validated, and the seed is longer. The deadline is not directly visible in the database.

### D10. Boundaries and rounding
Deadlines are inclusive: exactly 48 h before still counts. Half cents round in the customer's favor; any other fraction goes to the nearest cent. Hours are real elapsed hours, so a clock change does not shorten or extend a deadline.
- **Why:** boundary cases have one defined answer, and doubts favor the customer.
- **Gives up:** at most one cent per calculation.

### D11. No-show charge
Every booking is prepaid and stores a no-show charge as a percentage of the price: 50 or 100 for Flexible and Standard, always 100 for Non-refundable. It is separate from the cancellation policy and applies per passenger.
- A no-show gets back the price minus the charge. Date changes are no longer possible, because the departure has passed.
- Cancelling late never costs more than not showing up, so the late refund uses the same charge.
- If the operator cancelled the departure, D3 applies and there is no charge.
- **Why:** without the second rule, a customer with a 50% charge would do better by not telling the agency.
- **Gives up:** bookings paid on the day, which would need balances and collections.

### D12. Terms that reward waiting are rejected
A booking cannot be created if any refund tier is lower than its late refund (100% minus the no-show charge). For example, a 30% tier with a 50% no-show charge is invalid, because the late refund would be 50%. For the same reason, a later tier cannot pay more than an earlier one.
- **Why:** cancelling later must never pay more than cancelling earlier.
- **Gives up:** representing such terms, even if an agency wanted to sell them.

### D13. Descriptive policy IDs in one file
General policies live in `src/tour_aftersales_agent/policies.md`, one heading per policy: `## LATE-REFUND: Title`. The file ships inside the package.
- **Why:** an ID such as `LATE-REFUND` is readable in traces, tests and citations, and a wrong citation is easy to spot. A few short rules read better together.
- **Gives up:** a name can become outdated if its rule changes meaning, and the file gets long if the policies grow.

### D14. The cause is derived from facts
There is one refund function. It receives whether the operator cancelled the departure and whether the passenger was a no-show, and picks the cause in this order: operator cancellation, no-show, customer cancellation.
- **Why:** the precedence is in one place, and neither the caller nor the LLM can choose a more convenient cause.
- **Gives up:** the caller must look up both facts, even for a simple cancellation.

### D15. A cancelled passenger stays closed
If the operator cancels a departure after a passenger was already cancelled, that passenger gets no further refund.
- **Why:** the cancellation was settled under the terms that applied at that time.
- **Gives up:** a customer who cancelled shortly before the operator did gets less than one who waited.

### D16. A booking may not allow date changes
Its date change terms are then empty. If the operator cancels, the free date change of D3 still applies.
- **Why:** terms belong to each booking, and this is a common restriction.
- **Gives up:** one more case for the agent to explain.

### D17. A denied date change is a result, not an error
The calculator returns the reason: no-show, not in the terms, or deadline passed. Errors are left for impossible input, such as a no-show before departure.
- **Why:** a denial is a normal answer that the agent must explain and cite.
- **Gives up:** the caller must check `allowed`. The fee is empty when denied, so it cannot be mistaken for a free change.

### D18. A date change caps later refunds
After a date change chosen by the customer, a later refund cannot exceed the percentage in force when the change was made. If there are several changes, the lowest cap stays. Each passenger stores the cap. A cancellation by the operator still refunds 100%, and the free change it offers sets no new cap.
- **Why:** deadlines are counted from the new departure, so a change would reopen a refund. With Standard terms and a price of USD 100, cancelling 72 h before refunds USD 50. Without the cap, paying the USD 10 fee to move a month later and then cancelling would leave the customer with USD 90.
- **Rejected:** no refund at all after a change, because it is too harsh.
- **Gives up:** a customer who changed in good faith and then has a real problem is also limited.

### D19. Tests use a real PostgreSQL
Database tests run against the PostgreSQL in `compose.yaml`, locally and in CI, in a separate database that is recreated on each run. The tables come from the migrations, and each test is rolled back.
- **Why:** constraints, locks and transactions are part of the design (D8), and SQLite would behave differently.
- **Gives up:** the full test suite needs Docker running.

### D20. Departures in UTC, timezone on the tour
Departure times are stored in UTC, and each tour stores its timezone. The database layer rejects datetimes without a timezone.
- **Why:** PostgreSQL does not keep the original timezone, and "my Thursday tour" depends on the local day.
- **Gives up:** showing a departure always needs its tour.

### D21. Booking terms are stored as JSON
The terms of a booking are one JSON column. Our code validates them when they are created and again when they are read.
- **Why:** they never change after booking and are always used as a whole. Corrupt terms raise an error instead of producing a wrong refund.
- **Gives up:** the database does not validate their content, and searching bookings by a condition is harder.

### D22. Example data has fixed dates
The example data has its own fixed "now": Monday 15 March 2027 at noon in New York. Each of the 15 designed bookings covers one case, and a test checks its refund and date change fee.
- **Why:** every case always gives the same result, so evals can be compared across runs.
- **Gives up:** demos run on a simulated date, not on the real one.

## Open

None.
