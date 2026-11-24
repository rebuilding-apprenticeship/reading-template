// Tests for switch plan anytime. These ran green in CI for the beta.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { FakePayments, PaymentError } from "../planswitch/payments.ts";
import { prorate } from "../planswitch/proration.ts";
import { Subscriptions } from "../planswitch/subscriptions.ts";
import { SamePlan, switchPlan } from "../planswitch/switch.ts";

function world() {
  const subs = new Subscriptions();
  subs.add({ customer: "acme", plan: "team-m", periodStart: "2026-06-01", periodEnd: "2026-07-01", history: [] });
  return { subs, pay: new FakePayments() };
}

describe("prorate", () => {
  it("half a month", () => assert.equal(prorate(3_000, 15), 1_500));
  it("nothing left", () => assert.equal(prorate(3_000, 0), 0));
});

describe("switchPlan", () => {
  it("upgrade charges the new plan and refunds the old", async () => {
    const { subs, pay } = world();
    const r = await switchPlan(subs, pay, "acme", "business-m", "2026-06-16");
    assert.equal(r.daysLeft, 15);
    assert.equal(r.charged, 6_450);
    assert.equal(r.refunded, 2_450);
    assert.equal(pay.net("acme"), 4_000);
    assert.equal(subs.get("acme").plan, "business-m");
  });

  it("downgrade gives the customer money back", async () => {
    const { subs, pay } = world();
    await switchPlan(subs, pay, "acme", "starter-m", "2026-06-16");
    assert.equal(pay.net("acme"), 950 - 2_450);
  });

  it("same plan is refused", async () => {
    const { subs, pay } = world();
    await assert.rejects(switchPlan(subs, pay, "acme", "team-m", "2026-06-16"), SamePlan);
    assert.deepEqual(pay.movements, []);
  });

  it("a declined card changes nothing", async () => {
    const { subs, pay } = world();
    pay.failCharges = true;
    await assert.rejects(switchPlan(subs, pay, "acme", "business-m", "2026-06-16"), PaymentError);
    assert.equal(subs.get("acme").plan, "team-m");
  });

  it("a refund failure doesn't block the switch", async () => {
    const { subs, pay } = world();
    pay.failRefunds = true;
    const r = await switchPlan(subs, pay, "acme", "business-m", "2026-06-16");
    assert.ok(r.refundFailed);
    assert.equal(subs.get("acme").plan, "business-m");
  });
});
