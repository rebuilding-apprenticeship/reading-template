// Subscriptions: who is on which plan, and for which period. In production this is a table;
// here it is a map with the same operations.

export interface Subscription {
  customer: string;
  plan: string;
  periodStart: string; // YYYY-MM-DD
  periodEnd: string; // YYYY-MM-DD, exclusive: the first day of the next period
  history: string[];
}

export class NoSubscription extends Error {
  name = "NoSubscription";
}

export class Subscriptions {
  private subs = new Map<string, Subscription>();

  add(sub: Subscription): void {
    this.subs.set(sub.customer, sub);
  }

  get(customer: string): Subscription {
    const sub = this.subs.get(customer);
    if (!sub) throw new NoSubscription(`${customer} has no subscription`);
    return sub;
  }

  save(sub: Subscription): void {
    this.subs.set(sub.customer, sub);
  }
}
