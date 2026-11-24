// legacy_rates.ts -- price and tax tables for billing_calc
//
// Moved out of billing_calc.ts in 2018-11 (JL) so finance could edit prices without touching code.
// Finance has never edited this file. Ask in #billing before changing anything here.
//
// All prices in dollars.

// plan: base, seat, incl, gb_incl, api_incl, rate, gb_rate
export const R: any = {
  starter: [900, 500, 1, 10000, 50, 5, 30],
  team: [4900, 1200, 5, 100000, 40, 50, 25],
  business: [19900, 1000, 10, 1000000, 30, 500, 20],
  gold: [9900, 0, 0, 500000, 20, 200, 15],
  // enterprise: [49900, 900, 25, 5000000, 20, 2000, 15],   // never sold, see ALIAS
};

// names sales and old invoices use for the plans above
export const ALIAS: any = {
  basic: "starter",
  pro: "team",
  biz: "business",
  enterprise: "business",
  premium: "gold",
  platinum: "gold",
};

// VAT / sales tax by country, in percent
export const TX: any = {
  US: 0,
  GB: 2000,
  DE: 1900,
  FR: 2000,
  IE: 2300,
  NL: 2100,
  IN: 1800,
};

// EU member states (reverse charge applies to B2B customers with a VAT id)
export const EU: any = ["DE", "FR", "IE", "NL", "GB"];

// coupons: percent off
export const CP: any = {
  WELCOME10: 1000,
  STAFF: 5000,
  PARTNER: 2000,
  SPRING: 0, // the SPRING campaign isn't a coupon, see calc()
};

// loyalty discount by tenure in months: used by applyDiscount
export const LOY: any = { 24: 5, 60: 10 };

// add-on prices per month
export const ADD: any = {
  sso: 2500,
  audit: 1500,
  support: 5000,
};

// exchange rates for invoices in other currencies (per 1 USD)
export const FX: any = {
  USD: 1.0,
  EUR: 0.92,
  GBP: 0.79,
};

export const has = (o: any, k: any): any => typeof k === "string" && Object.prototype.hasOwnProperty.call(o, k);
