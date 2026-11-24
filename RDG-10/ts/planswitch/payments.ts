// The payment provider, as the switch sees it. The real client talks to the provider's API;
// this one keeps a list of what happened, and can be told to fail, for local runs and tests.

export class PaymentError extends Error {
  name = "PaymentError"; // the provider refused the request or didn't answer in time
}

export interface Movement {
  id: string;
  customer: string;
  kind: "charge" | "refund";
  amount: number; // cents, always positive
  reason: string;
}

export interface Payments {
  charge(customer: string, amount: number, reason: string): Promise<Movement>;
  refund(customer: string, amount: number, reason: string): Promise<Movement>;
}

export class FakePayments implements Payments {
  failCharges = false;
  failRefunds = false;
  movements: Movement[] = [];
  private nextId = 1;

  async charge(customer: string, amount: number, reason: string): Promise<Movement> {
    if (this.failCharges) throw new PaymentError("card declined");
    return this.record(customer, "charge", amount, reason);
  }

  async refund(customer: string, amount: number, reason: string): Promise<Movement> {
    if (this.failRefunds) throw new PaymentError("timed out waiting for the provider");
    return this.record(customer, "refund", amount, reason);
  }

  private record(customer: string, kind: Movement["kind"], amount: number, reason: string): Movement {
    const m: Movement = { id: `pm_${this.nextId++}`, customer, kind, amount, reason };
    this.movements.push(m);
    return m;
  }

  /** What the customer has paid in total: charges minus refunds. */
  net(customer: string): number {
    return this.movements
      .filter((m) => m.customer === customer)
      .reduce((sum, m) => sum + (m.kind === "charge" ? m.amount : -m.amount), 0);
  }
}
