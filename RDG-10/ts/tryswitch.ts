// Run one plan switch from a JSON scenario and print what the customer was charged and refunded.
//
//     node --experimental-strip-types tryswitch.ts scenarios/monthly-upgrade.json
//
// A scenario: {"customer": "acme", "plan": "team-m", "period_start": "2026-03-01",
// "period_end": "2026-04-01", "switch_to": "business-m", "today": "2026-03-11",
// "refund_fails": false}. Amounts in the output are cents.

import fs from "node:fs";
import { FakePayments } from "./planswitch/payments.ts";
import { Subscriptions } from "./planswitch/subscriptions.ts";
import { switchPlan } from "./planswitch/switch.ts";

async function main(path: string): Promise<void> {
  const s = JSON.parse(fs.readFileSync(path, "utf8"));
  const subs = new Subscriptions();
  subs.add({ customer: s.customer, plan: s.plan, periodStart: s.period_start, periodEnd: s.period_end, history: [] });
  const payments = new FakePayments();
  payments.failRefunds = Boolean(s.refund_fails);
  payments.failCharges = Boolean(s.charge_fails);
  const out: Record<string, unknown> = { scenario: s };
  try {
    const r = await switchPlan(subs, payments, s.customer, s.switch_to, s.today);
    out.result = {
      customer: r.customer, old_plan: r.oldPlan, new_plan: r.newPlan, days_left: r.daysLeft,
      charged: r.charged, refunded: r.refunded, refund_failed: r.refundFailed,
    };
  } catch (e) {
    const err = e as Error;
    out.error = `${err.name}: ${err.message}`;
  }
  out.movements = payments.movements;
  out.net_paid = payments.net(s.customer);
  out.plan_now = subs.get(s.customer).plan;
  console.log(JSON.stringify(out, null, 2));
}

if (process.argv.length !== 3) {
  console.error("usage: node --experimental-strip-types tryswitch.ts <scenario.json>");
  process.exit(2);
}
await main(process.argv[2]);
