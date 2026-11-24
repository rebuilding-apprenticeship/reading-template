// The plans customers can be on. Prices are in cents, per billing period.

export interface Plan {
  code: string;
  name: string;
  price: number; // cents per billing period
  period: "monthly" | "annual";
}

const list: Plan[] = [
  { code: "starter-m", name: "Starter (monthly)", price: 1_900, period: "monthly" },
  { code: "team-m", name: "Team (monthly)", price: 4_900, period: "monthly" },
  { code: "business-m", name: "Business (monthly)", price: 12_900, period: "monthly" },
  { code: "starter-y", name: "Starter (annual)", price: 19_000, period: "annual" },
  { code: "team-y", name: "Team (annual)", price: 49_000, period: "annual" },
  { code: "business-y", name: "Business (annual)", price: 129_000, period: "annual" },
];

export const PLANS: ReadonlyMap<string, Plan> = new Map(list.map((p) => [p.code, p]));

export class UnknownPlan extends Error {
  name = "UnknownPlan";
}

export function plan(code: string): Plan {
  const p = PLANS.get(code);
  if (!p) throw new UnknownPlan(`no plan called '${code}'`);
  return p;
}
