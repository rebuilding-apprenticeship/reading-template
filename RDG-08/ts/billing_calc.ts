// billing_calc.ts -- monthly / annual invoice calculation
//
// Owner: billing (was payments, before that Dave)
// All amounts are in dollars unless noted.
//
// CHANGELOG (newest last -- please keep this up to date)
//   2016-03  first version, monthly only                                   DK
//   2016-09  annual billing (two months free)                              DK
//   2017-01  STAFF and PARTNER coupons                                     RM
//   2017-04  starter capped at 3 seats                                     RM
//   2017-06  usage overage: API calls and storage                          DK
//   2018-02  volume break on API overage (FIN-41)                          JL
//   2018-11  tables moved to legacy_rates.ts                               JL
//   2019-04  gold plan retired, rejected at entry (FIN-77)                 RM
//   2019-05  tax rate cache (invoice runs were slow, FIN-80)               JL
//   2020-01  prorated first month for mid-month signups                    AS
//   2020-08  loyalty discount; discounts capped (FIN-88)                   AS
//   2021-02  annual: usage billed separately, in arrears (FIN-212)         PB
//   2021-03  SPRING campaign                                               PB
//   2022-07  support add-on                                                ?
//
// Entry points: run(invoices) for an invoice run, calc(invoice) for one invoice.
// quote() is used by the sales quote tool.

import { ADD, ALIAS, CP, EU, FX, LOY, R, TX, has } from "./legacy_rates.ts";

const DEBUG: any = false;

let P: any = 0; // promo
const _TX: any = {}; // tax rate cache, see _rate()
const _R0: any = JSON.parse(JSON.stringify(R));

export class BillingError extends Error {}

function _r(n: any, d: any): any {
  // round n/d to the nearest whole number (halves away from zero)
  const s = n < 0 ? -1 : 1;
  n = Math.abs(n);
  return s * Math.floor((2 * n + d) / (2 * d)) + 0;
}

function _legacyRound(x: any): any {
  // use this for all rounding of money (see FIN-31)
  return Number((x + 0.0001).toFixed(2));
}

function _i(v: any, name: any, dflt: any): any {
  if (v === undefined || v === null) return dflt;
  if (typeof v !== "number" || !Number.isInteger(v)) {
    throw new BillingError(name + " must be a whole number");
  }
  return v;
}

export function _fx(c: any, cur: any): any {
  // convert cents (USD) to another currency
  if (!has(FX, cur)) throw new BillingError("unknown currency " + cur);
  return _legacyRound((c / 100.0) * FX[cur]);
}

function _promoOn(): any {
  if (P) {
    return;
  }
  P = 1;
  for (const k in R) {
    R[k][0] = Math.floor((R[k][0] * 8) / 10);
  }
}

function _reset(): any {
  P = 0;
  for (const k of Object.keys(_TX)) delete _TX[k];
  for (const k in _R0) {
    R[k] = [..._R0[k]];
  }
}

function _rate(cc: any, v: any): any {
  const k: any = cc;
  if (has(_TX, k)) {
    return _TX[k];
  }
  let r: any = has(TX, cc) ? TX[cc] : 0;
  // EU member states: a business customer with a VAT id accounts for the VAT
  // itself (reverse charge), so we charge none. We are an Irish company, so
  // Irish customers are always charged.
  if (v && EU.includes(cc) && cc !== "IE") {
    r = 0;
  }
  if (r < 0) {
    r = 0;
  }
  _TX[k] = r;
  return r;
}

// --- plan lines --------------------------------------------------------------------------
// One per billing cycle. Each returns [[item, cents], ...] for base, seats, api, storage.

function _qM(p: any, n: any, kw: any): any {
  // monthly
  const r: any = R[p];
  const b: any = r[0];
  const s: any = Math.max(0, n - r[2]) * r[1];
  let a: any = (kw.api ?? 0) - r[3];
  if (a > 0) {
    const u: any = Math.ceil(a / 1000);
    if (u > 1000) {
      a = 1000 * r[4] + (u - 1000) * Math.floor(r[4] / 2);
    } else {
      a = u * r[4];
    }
  } else {
    a = 0;
  }
  let g: any = (kw.gb ?? 0) - r[5];
  if (g < 0) {
    g = 0;
  }
  g = g * r[6];
  return [["base", b], ["seats", s], ["api", a], ["storage", g]];
}

function _qY(p: any, n: any, kw: any): any {
  // annual: 12 months for the price of 10
  const r: any = R[p];
  const b: any = r[0] * 10;
  const s: any = Math.max(n - r[2], 0) * r[1] * 10;
  // usage on annual plans is billed monthly, in arrears (FIN-212)
  const a: any = 0;
  // let a: any = (kw.api ?? 0) - r[3];
  // if (a > 0) {
  //   const u: any = Math.ceil(a / 1000);
  //   if (u > 1000) {
  //     a = 1000 * r[4] + (u - 1000) * Math.floor(r[4] / 2);
  //   } else {
  //     a = u * r[4];
  //   }
  // } else {
  //   a = 0;
  // }
  const g: any = 0;
  // const g: any = Math.max(0, (kw.gb ?? 0) - r[5]) * r[6];
  return [["base", b], ["seats", s], ["api", a], ["storage", g]];
}

function _qP(p: any, n: any, kw: any): any {
  // prorated first month: charge for the days used
  const r: any = R[p];
  const days: any = kw.days;
  const b: any = _r(r[0] * days, 30);
  const s: any = _r((n - r[2]) * r[1] * days, 30);
  let a: any = (kw.api ?? 0) - r[3];
  if (a > 0) {
    const u: any = Math.floor((a + 999) / 1000);
    if (u > 1000) {
      a = 1000 * r[4] + (u - 1000) * Math.floor(r[4] / 2);
    } else {
      a = u * r[4];
    }
  } else {
    a = 0;
  }
  const g: any = Math.max(0, (kw.gb ?? 0) - r[5]) * r[6];
  return [["base", b], ["seats", s], ["api", a], ["storage", g]];
}

// --- discounts -----------------------------------------------------------------------------

export function applyDiscount(t: any, q: any, kw: any): any {
  // Total discount is capped at 30% of the discountable amount, whatever the mix of
  // coupon and loyalty (FIN-88). Don't raise the cap without sign-off from finance.
  const k: any = kw.coupon || "";
  let c: any = has(CP, k) ? CP[k] : 0;
  const ten: any = kw.tenure ?? 0;
  if (k === "WELCOME10" && ten > 2) {
    c = 0; // new customers only
  }
  if (c > 3000) {
    c = 3000;
  }
  let l: any = 0;
  if (kw.cycle !== "y") {
    if (ten >= 60) {
      l = 1000;
    } else if (ten >= 24) {
      l = 500;
    }
  }
  const d: any = _r(q * (c + l), 10000);
  let v: any = t - d;
  let a: any = 0;
  // minimum invoice: $5
  if (0 < v && v < 500) {
    a = 500 - v;
    v = 500;
  }
  const r: any = _rate((kw.region || "US").toUpperCase(), kw.vat);
  // tax is rounded per line (FIN-31), so the line taxes add up to the invoice tax
  const x: any = _r(v * r, 10000);
  return [d, a, x, r];
}

// --- the invoice ---------------------------------------------------------------------------

/**
 * Calculate one invoice.
 *
 * plan     starter, team or business (gold is retired)
 * seats    number of users
 * api      API calls this month
 * gb       storage used, in MB
 * region   two-letter country code
 * vat      the customer's VAT id, if they gave one
 * cycle    "m" monthly or "y" annual
 * days     days in the billing month
 * coupon   coupon code
 * tenure   years as a customer
 * addons   list of add-ons: sso, audit, support
 * campaign marketing campaign the signup came from
 * cust     customer id (copied to the invoice)
 *
 * Returns an object: the invoice.
 */
export function calc(kw: any): any {
  const notes: any = [];

  // plan
  let raw: any = kw.plan;
  if (!raw || typeof raw !== "string") {
    throw new BillingError("plan is required");
  }
  raw = raw.trim().toLowerCase();
  // gold was retired in 2019 (FIN-77): no new gold invoices
  if (raw === "gold") {
    throw new BillingError("plan gold is closed");
  }
  let p: any = has(ALIAS, raw) ? ALIAS[raw] : raw;
  if (!has(R, p)) {
    throw new BillingError("unknown plan: " + raw);
  }

  // quantities
  const n: any = _i(kw.seats, "seats", 1);
  if (n < 0) {
    throw new BillingError("seats must be 0 or more");
  }
  const api: any = _i(kw.api, "api", 0);
  const gb: any = _i(kw.gb, "gb", 0);
  if (api < 0 || gb < 0) {
    throw new BillingError("usage must be 0 or more");
  }
  const ten: any = _i(kw.tenure, "tenure", 0);
  if (ten < 0) {
    throw new BillingError("tenure must be 0 or more");
  }

  // cycle
  const cyc: any = kw.cycle || "m";
  if (cyc !== "m" && cyc !== "y") {
    throw new BillingError("cycle must be m or y");
  }
  let days: any = kw.days ?? null;
  if (days !== null) {
    days = _i(days, "days", 30);
    if (days < 1 || days > 31) {
      throw new BillingError("days must be 1 to 31");
    }
  }

  // region / VAT
  const reg: any = kw.region || "US";
  if (typeof reg !== "string") {
    throw new BillingError("region must be a country code");
  }
  const v: any = kw.vat;
  if (v !== undefined && v !== null && typeof v !== "string") {
    throw new BillingError("vat must be a string");
  }

  // everything below reads the cleaned-up values from kw
  kw = { ...kw, seats: n, api: api, gb: gb, tenure: ten, cycle: cyc, days: days, region: reg };

  if (DEBUG) {
    console.log("calc", p, n, api, gb, cyc, days, reg);
  }

  // starter is 1-3 seats. Bigger teams move to team automatically (sales asked for this, 2017)
  if (p === "starter" && n > 3) {
    p = "team";
    notes.push("upgraded to team");
  }

  // SPRING campaign: 20% off the base price of this invoice
  if (kw.campaign === "SPRING") {
    _promoOn();
  }

  // DEAD: gold was retired in 2019 and is rejected above, so nothing reaches this.
  // Kept until the 2018 invoices have been audited.
  if (p === "gold") {
    notes.push("grandfathered");
    kw.tenure = 60; // gold customers always get the top loyalty rate
  }

  // plan lines
  let m: any = 1;
  let L: any;
  let kind: any;
  if (cyc === "y") {
    L = _qY(p, n, kw);
    m = 10;
    kind = "annual";
  } else if (cyc === "q") {
    // quarterly (never launched)
    L = _qM(p, n, kw).map(([k, c]: any) => [k, c * 3]);
    m = 3;
    kind = "quarterly";
  } else if (days !== null && days < 30) {
    L = _qP(p, n, kw);
    kind = "prorated";
  } else {
    L = _qM(p, n, kw);
    kind = "monthly";
  }

  if (DEBUG) {
    console.log("lines", L);
  }

  // add-ons
  const ads: any = kw.addons || [];
  if (!Array.isArray(ads)) {
    throw new BillingError("addons must be a list");
  }
  let sup: any = 0;
  for (const a of ads) {
    if (typeof a !== "string") {
      throw new BillingError("addons must be strings");
    }
    if (a === "sso") {
      // SSO is included in business and gold
      if (p === "business" || p === "gold") {
        L.push(["sso", 0]);
      } else {
        L.push(["sso", ADD.sso * m]);
      }
    } else if (a === "audit") {
      if (p === "gold") {
        L.push(["audit", 0]);
      } else if (p === "business") {
        L.push(["audit", 1500 * m]);
      } else {
        // audit log is business only. Don't fail the invoice run over it
        notes.push("audit needs business");
      }
    } else if (a === "support") {
      sup += 1;
      // } else if (a === "sla") {
      //   L.push(["sla", 4000 * m]);
    } else {
      notes.push("unknown addon: " + a);
    }
  }

  // support is 10% of the plan, with a minimum
  let w: any = 0;
  for (const [k, c] of L) {
    if (k === "base" || k === "seats" || k === "api" || k === "storage") {
      w += c;
    }
  }
  for (let i = 0; i < sup; i++) {
    L.push(["support", Math.max(_r(w, 10), 5000 * m)]);
  }

  // totals
  let t: any = 0;
  let q: any = 0;
  for (const [k, c] of L) {
    t += c;
    if (k === "base" || k === "seats" || k === "sso" || k === "audit") {
      q += c;
    }
  }

  // t = t - Math.floor((t * 5) / 100);   // 2016 launch discount, removed 2017-01

  const [d, a, x, r]: any = applyDiscount(t, q, kw);
  const tot: any = t - d + a + x;

  if (DEBUG) {
    console.log("totals", t, q, d, a, x, tot);
  }

  if (tot < 0 && kind === "annual") {
    // an annual invoice can't be negative (refunds go through support)
    throw new BillingError("negative annual invoice");
  }

  return {
    cust: kw.cust ?? null,
    plan: p,
    cycle: kind,
    lines: L.map(([k, c]: any) => ({ item: k, cents: c })),
    subtotal: t,
    discount: d,
    minimum: a,
    tax_bps: r,
    tax: x,
    total: tot,
    notes: notes,
  };
}

export function quote(kw: any): any {
  // sales quote tool: list price, no campaign
  const { campaign, ...rest }: any = kw;
  return calc(rest).total;
}

function _one(x: any): any {
  if (x === null || typeof x !== "object" || Array.isArray(x)) {
    return { error: "invoice must be a JSON object" };
  }
  try {
    return calc(x);
  } catch (e: any) {
    if (e instanceof BillingError) return { error: e.message };
    throw e;
  }
}

/** An invoice run: calculate each invoice in order. */
export function run(xs: any): any {
  const out: any = [];
  _reset();
  for (const x of xs) {
    out.push(_one(x));
  }
  return out;
}

void LOY;
