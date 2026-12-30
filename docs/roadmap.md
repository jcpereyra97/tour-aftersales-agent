# Roadmap

## Stage 1: Base (no LLM)

One task per session, 1 hour at most. If a task does not fit, split it instead of extending the session.

- [x] **1. Project skeleton.** uv project, ruff, pytest, one passing test, GitHub Actions, MIT license.
  Done when: CI is green on the public repo.
- [x] **2. Policies.** Write the general rules (D1) in Markdown with stable IDs, plus a small loader.
  Done when: a test loads every policy and rejects duplicate IDs.
- [x] **3. Refunds from booking terms.** Validated terms (D9) and a pure function for customer cancellations, including the late refund (D11).
  Done when: tests cover the three templates and one custom set of terms, just before, at and just after each deadline, and invalid terms are rejected.
- [x] **4. Operator cancellation and no-show.** Add causes and their precedence over the fare.
  Done when: tests cover weather on a non-refundable fare, no-show charges of 50% and 100%, and every returned policy ID exists.
- [x] **5. Date changes.** Pure function for eligibility and fee, from the booking terms.
  Done when: a test shows a booking with no refund but an allowed date change.
- [x] **5b. Refund cap after a date change.** Apply D18 in the refund and date change functions, and state it in the policies.
  Done when: a test shows that changing the date and then cancelling refunds no more than the percentage in force before the change.
- [ ] **6. Database.** PostgreSQL in Docker Compose, SQLAlchemy, first Alembic migration with tours and departures.
  Done when: the migration runs locally and in CI.
- [ ] **7. Bookings.** Customers, bookings with their terms, and passengers with their refund cap (D18), with constraints.
  Done when: a test stores a booking whose passengers have different statuses and departures, and two bookings with the same fare and different terms.
- [ ] **8. Scenario seed.** About 15 hand-designed bookings, each with a comment naming the case it covers.
  Done when: one command loads them, including two bookings on the same Thursday for one customer.
- [ ] **9. Filler seed.** Generate the rest, up to about 50 bookings, with a fixed random seed.
  Done when: two runs give the same data and no departure exceeds its capacity.
- [ ] **10. Queries.** Find bookings and check availability.
  Done when: a test proves that a customer cannot see another customer's booking.
- [ ] **11. Proposals.** Tables and creation of a proposal with several actions. It changes no booking.
  Done when: a proposal to cancel two passengers and move two is stored with its amounts and policy IDs.
- [ ] **12. Execution.** Execute an approved proposal in one transaction, with a unique key.
  Done when: executing twice refunds once, and a lack of seats leaves everything unchanged.
- [ ] **13. Stage review.** Test the four hard cases end to end without an LLM. Update the docs.
  Done when: the four cases pass in CI and the owner can explain each decision.

The four hard cases: ambiguous booking, combined request, operator cancellation on a non-refundable fare, and date change when no refund applies.

## Later stages

Tasks are written when each stage starts. See the scope in `CLAUDE.md`.
