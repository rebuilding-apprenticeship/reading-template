// Switch plan anytime: move a customer to another plan in the middle of a billing period.
//
// The customer pays for the rest of the period on the new plan, and gets back what they hadn't
// used of the old one. The period itself doesn't change.

import { plan } from "./catalog.ts";
import { PaymentError, type Payments } from "./payments.ts";
import { daysLeft, prorate } from "./proration.ts";
import type { Subscriptions } from "./subscriptions.ts";
import { log } from "./log.ts";

export class SamePlan extends Error {
  name = "SamePlan";
}

export interface SwitchResult {
  customer: string;
  oldPlan: string;
  newPlan: string;
  daysLeft: number;
  charged: number; // cents
  refunded: number; // cents
  refundFailed: boolean;
}

export async function switchPlan(
  subs: Subscriptions,
  payments: Payments,
  customer: string,
  newPlan: string,
  today: string,
): Promise<SwitchResult> {
  const sub = subs.get(customer);
  if (sub.plan === newPlan) throw new SamePlan(`${customer} is already on ${newPlan}`);
  const oldP = plan(sub.plan);
  const newP = plan(newPlan);

  const days = daysLeft(sub.periodEnd, today);
  const unused = prorate(oldP.price, days);
  const cost = prorate(newP.price, days);

  // Charge for the new plan first, so nobody gets the better plan without paying for it.
  // If the card is declined we stop here and nothing has changed.
  await payments.charge(customer, cost, `switch to ${newP.code}: ${days} days`);

  sub.plan = newP.code;
  sub.history.push(`${today} ${oldP.code} -> ${newP.code}`);
  subs.save(sub);

  let refunded = 0;
  let refundFailed = false;
  if (unused > 0) {
    try {
      await payments.refund(customer, unused, `unused ${oldP.code}: ${days} days`);
      refunded = unused;
    } catch (e) {
      if (!(e instanceof PaymentError)) throw e;
      // Safe to carry on: the nightly reconciliation job picks up failed refunds and retries them.
      log.warn(`refund of ${unused} for ${customer} failed: ${e.message}`);
      refundFailed = true;
    }
  }

  log.info(`switched ${customer} from ${oldP.code} to ${newP.code}: charged ${cost}, refunded ${refunded}`);
  return { customer, oldPlan: oldP.code, newPlan: newP.code, daysLeft: days, charged: cost, refunded, refundFailed };
}
