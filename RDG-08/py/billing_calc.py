# billing_calc.py -- monthly / annual invoice calculation
#
# Owner: billing (was payments, before that Dave)
# All amounts are in dollars unless noted.
#
# CHANGELOG (newest last -- please keep this up to date)
#   2016-03  first version, monthly only                                   DK
#   2016-09  annual billing (two months free)                              DK
#   2017-01  STAFF and PARTNER coupons                                     RM
#   2017-04  starter capped at 3 seats                                     RM
#   2017-06  usage overage: API calls and storage                          DK
#   2018-02  volume break on API overage (FIN-41)                          JL
#   2018-11  tables moved to legacy_rates.py                               JL
#   2019-04  gold plan retired, rejected at entry (FIN-77)                 RM
#   2019-05  tax rate cache (invoice runs were slow, FIN-80)               JL
#   2020-01  prorated first month for mid-month signups                    AS
#   2020-08  loyalty discount; discounts capped (FIN-88)                   AS
#   2021-02  annual: usage billed separately, in arrears (FIN-212)         PB
#   2021-03  SPRING campaign                                               PB
#   2022-07  support add-on                                                ?
#
# Entry points: run(invoices) for an invoice run, calc(**invoice) for one invoice.
# quote() is used by the sales quote tool.

import copy

from legacy_rates import ADD, ALIAS, CP, EU, FX, LOY, R, TX

DEBUG = False

P = 0  # promo
_TX = {}  # tax rate cache, see _rate()
_R0 = copy.deepcopy(R)


class BillingError(Exception):
    pass


def _r(n, d):
    # round n/d to the nearest whole number (halves away from zero)
    s = -1 if n < 0 else 1
    n = abs(n)
    return s * ((2 * n + d) // (2 * d))


def _legacy_round(x):
    # use this for all rounding of money (see FIN-31)
    return float("%.2f" % (x + 0.0001))


def _i(v, name, dflt):
    if v is None:
        return dflt
    if isinstance(v, bool):
        raise BillingError(name + " must be a whole number")
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    if not isinstance(v, int):
        raise BillingError(name + " must be a whole number")
    return v


def _fx(c, cur):
    # convert cents (USD) to another currency
    if cur not in FX:
        raise BillingError("unknown currency " + cur)
    return _legacy_round(c / 100.0 * FX[cur])


def _promo_on():
    global P
    if P:
        return
    P = 1
    for k in R:
        R[k][0] = R[k][0] * 8 // 10


def _reset():
    global P
    P = 0
    _TX.clear()
    for k in _R0:
        R[k] = list(_R0[k])


def _rate(cc, v):
    k = cc
    if k in _TX:
        return _TX[k]
    r = TX.get(cc, 0)
    # EU member states: a business customer with a VAT id accounts for the VAT
    # itself (reverse charge), so we charge none. We are an Irish company, so
    # Irish customers are always charged.
    if v and cc in EU and cc != "IE":
        r = 0
    if r < 0:
        r = 0
    _TX[k] = r
    return r


# --- plan lines --------------------------------------------------------------------------
# One per billing cycle. Each returns [(item, cents), ...] for base, seats, api, storage.


def _q_m(p, n, **kw):
    # monthly
    r = R[p]
    b = r[0]
    s = max(0, n - r[2]) * r[1]
    a = kw.get("api", 0) - r[3]
    if a > 0:
        u = (a + 999) // 1000
        if u > 1000:
            a = 1000 * r[4] + (u - 1000) * (r[4] // 2)
        else:
            a = u * r[4]
    else:
        a = 0
    g = kw.get("gb", 0) - r[5]
    if g < 0:
        g = 0
    g = g * r[6]
    return [("base", b), ("seats", s), ("api", a), ("storage", g)]


def _q_y(p, n, **kw):
    # annual: 12 months for the price of 10
    r = R[p]
    b = r[0] * 10
    s = max(n - r[2], 0) * r[1] * 10
    # usage on annual plans is billed monthly, in arrears (FIN-212)
    a = 0
    # a = kw.get("api", 0) - r[3]
    # if a > 0:
    #     u = (a + 999) // 1000
    #     if u > 1000:
    #         a = 1000 * r[4] + (u - 1000) * (r[4] // 2)
    #     else:
    #         a = u * r[4]
    # else:
    #     a = 0
    g = 0
    # g = max(0, kw.get("gb", 0) - r[5]) * r[6]
    return [("base", b), ("seats", s), ("api", a), ("storage", g)]


def _q_p(p, n, **kw):
    # prorated first month: charge for the days used
    r = R[p]
    days = kw["days"]
    b = _r(r[0] * days, 30)
    s = _r((n - r[2]) * r[1] * days, 30)
    a = kw.get("api", 0) - r[3]
    if a > 0:
        u = -(-a // 1000)
        if u > 1000:
            a = 1000 * r[4] + (u - 1000) * (r[4] // 2)
        else:
            a = u * r[4]
    else:
        a = 0
    g = max(0, kw.get("gb", 0) - r[5]) * r[6]
    return [("base", b), ("seats", s), ("api", a), ("storage", g)]


# --- discounts -----------------------------------------------------------------------------


def apply_discount(t, q, **kw):
    # Total discount is capped at 30% of the discountable amount, whatever the mix of
    # coupon and loyalty (FIN-88). Don't raise the cap without sign-off from finance.
    k = kw.get("coupon") or ""
    c = CP.get(k, 0)
    ten = kw.get("tenure", 0)
    if k == "WELCOME10" and ten > 2:
        c = 0  # new customers only
    if c > 3000:
        c = 3000
    l = 0
    if kw.get("cycle") != "y":
        if ten >= 60:
            l = 1000
        elif ten >= 24:
            l = 500
    d = _r(q * (c + l), 10000)
    v = t - d
    a = 0
    # minimum invoice: $5
    if 0 < v < 500:
        a = 500 - v
        v = 500
    r = _rate((kw.get("region") or "US").upper(), kw.get("vat"))
    # tax is rounded per line (FIN-31), so the line taxes add up to the invoice tax
    x = _r(v * r, 10000)
    return d, a, x, r


# --- the invoice ---------------------------------------------------------------------------


def calc(**kw):
    """Calculate one invoice.

    plan     starter, team or business (gold is retired)
    seats    number of users
    api      API calls this month
    gb       storage used, in MB
    region   two-letter country code
    vat      the customer's VAT id, if they gave one
    cycle    "m" monthly or "y" annual
    days     days in the billing month
    coupon   coupon code
    tenure   years as a customer
    addons   list of add-ons: sso, audit, support
    campaign marketing campaign the signup came from
    cust     customer id (copied to the invoice)

    Returns a dict: the invoice.
    """
    notes = []

    # plan
    raw = kw.get("plan")
    if not raw or not isinstance(raw, str):
        raise BillingError("plan is required")
    raw = raw.strip().lower()
    # gold was retired in 2019 (FIN-77): no new gold invoices
    if raw == "gold":
        raise BillingError("plan gold is closed")
    p = ALIAS.get(raw, raw)
    if p not in R:
        raise BillingError("unknown plan: " + raw)

    # quantities
    n = _i(kw.get("seats"), "seats", 1)
    if n < 0:
        raise BillingError("seats must be 0 or more")
    api = _i(kw.get("api"), "api", 0)
    gb = _i(kw.get("gb"), "gb", 0)
    if api < 0 or gb < 0:
        raise BillingError("usage must be 0 or more")
    ten = _i(kw.get("tenure"), "tenure", 0)
    if ten < 0:
        raise BillingError("tenure must be 0 or more")

    # cycle
    cyc = kw.get("cycle") or "m"
    if cyc not in ("m", "y"):
        raise BillingError("cycle must be m or y")
    days = kw.get("days")
    if days is not None:
        days = _i(days, "days", 30)
        if days < 1 or days > 31:
            raise BillingError("days must be 1 to 31")

    # region / VAT
    reg = kw.get("region") or "US"
    if not isinstance(reg, str):
        raise BillingError("region must be a country code")
    v = kw.get("vat")
    if v is not None and not isinstance(v, str):
        raise BillingError("vat must be a string")

    # everything below reads the cleaned-up values from kw
    kw.update(seats=n, api=api, gb=gb, tenure=ten, cycle=cyc, days=days, region=reg)

    if DEBUG:
        print("calc", p, n, api, gb, cyc, days, reg)

    # starter is 1-3 seats. Bigger teams move to team automatically (sales asked for this, 2017)
    if p == "starter" and n > 3:
        p = "team"
        notes.append("upgraded to team")

    # SPRING campaign: 20% off the base price of this invoice
    if kw.get("campaign") == "SPRING":
        _promo_on()

    # DEAD: gold was retired in 2019 and is rejected above, so nothing reaches this.
    # Kept until the 2018 invoices have been audited.
    if p == "gold":
        notes.append("grandfathered")
        kw["tenure"] = 60  # gold customers always get the top loyalty rate

    # plan lines
    m = 1
    if cyc == "y":
        L = _q_y(p, n, **kw)
        m = 10
        kind = "annual"
    elif cyc == "q":
        # quarterly (never launched)
        L = [(k, c * 3) for k, c in _q_m(p, n, **kw)]
        m = 3
        kind = "quarterly"
    elif days is not None and days < 30:
        L = _q_p(p, n, **kw)
        kind = "prorated"
    else:
        L = _q_m(p, n, **kw)
        kind = "monthly"

    if DEBUG:
        print("lines", L)

    # add-ons
    ads = kw.get("addons") or []
    if not isinstance(ads, list):
        raise BillingError("addons must be a list")
    sup = 0
    for a in ads:
        if not isinstance(a, str):
            raise BillingError("addons must be strings")
        if a == "sso":
            # SSO is included in business and gold
            if p in ("business", "gold"):
                L.append(("sso", 0))
            else:
                L.append(("sso", ADD["sso"] * m))
        elif a == "audit":
            if p == "gold":
                L.append(("audit", 0))
            elif p == "business":
                L.append(("audit", 1500 * m))
            else:
                # audit log is business only. Don't fail the invoice run over it
                notes.append("audit needs business")
        elif a == "support":
            sup += 1
        # elif a == "sla":
        #     L.append(("sla", 4000 * m))
        else:
            notes.append("unknown addon: " + a)

    # support is 10% of the plan, with a minimum
    w = 0
    for k, c in L:
        if k in ("base", "seats", "api", "storage"):
            w += c
    for _ in range(sup):
        L.append(("support", max(_r(w, 10), 5000 * m)))

    # totals
    t = 0
    q = 0
    for k, c in L:
        t += c
        if k in ("base", "seats", "sso", "audit"):
            q += c

    # t = t - (t * 5 // 100)   # 2016 launch discount, removed 2017-01

    d, a, x, r = apply_discount(t, q, **kw)
    tot = t - d + a + x

    if DEBUG:
        print("totals", t, q, d, a, x, tot)

    if tot < 0 and kind == "annual":
        # an annual invoice can't be negative (refunds go through support)
        raise BillingError("negative annual invoice")

    return {
        "cust": kw.get("cust"),
        "plan": p,
        "cycle": kind,
        "lines": [{"item": k, "cents": c} for k, c in L],
        "subtotal": t,
        "discount": d,
        "minimum": a,
        "tax_bps": r,
        "tax": x,
        "total": tot,
        "notes": notes,
    }


def quote(**kw):
    # sales quote tool: list price, no campaign
    kw.pop("campaign", None)
    return calc(**kw)["total"]


def _one(x):
    if not isinstance(x, dict):
        return {"error": "invoice must be a JSON object"}
    try:
        return calc(**x)
    except BillingError as e:
        return {"error": str(e)}


def run(xs):
    """An invoice run: calculate each invoice in order."""
    out = []
    _reset()
    for x in xs:
        out.append(_one(x))
    return out
