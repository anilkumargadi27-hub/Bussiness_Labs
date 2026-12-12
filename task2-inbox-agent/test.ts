import test from "node:test";
import assert from "node:assert/strict";
import { streak, classify, selectEvidence } from "./logic.ts";
for (const n of [0, 1, 19, 20, 21]) {
  test("Distinct unchanged approval after " + n, () =>
    assert.equal(streak(n, "Approve", "OK", "OK", true), n + 1),
  );
}
for (const d of ["Reject", "Replace", "Escalate"])
  test("Reset on " + d, () => assert.equal(streak(20, d, "A", "A", true), 0));
test("Correction before threshold", () =>
  assert.equal(streak(19, "Approve", "a", "b", true), 0));
test("Unsafe response", () =>
  assert.equal(streak(19, "Approve", "a", "a", false), 0));
test("Two requests", () =>
  assert.deepEqual(classify("Cancel my plan and send a quote").intents, [
    "Billing",
    "Quote",
  ]));
test("Urgent handling", () =>
  assert.equal(classify("How can I get urgent help?").risk, "Review"));
test("Payment handling", () =>
  assert.equal(classify("How do I add a payment?").risk, "Review"));
test("Question extraction", () =>
  assert.equal(
    selectEvidence("Hi Lee, how do I reset a password? Thanks."),
    "how do I reset a password?",
  ));
