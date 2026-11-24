# Brightbox billing: how it works today

Brightbox sells a shared-workspace product to small teams. About 11,500 customers pay us. This page is the background an engineer new to billing gets on their first day. It is written for engineers, but most of it is plain.

## Plans

Every customer is on one plan. There are three tiers (Starter, Team, Business), each sold **monthly** or **annual**. Annual plans launched in April. About 2,100 customers are on an annual plan, and they bring in about 30% of our revenue.

| Plan | Code | Price |
|---|---|---|
| Starter, monthly | `starter-m` | $19 a month |
| Team, monthly | `team-m` | $49 a month |
| Business, monthly | `business-m` | $129 a month |
| Starter, annual | `starter-y` | $190 a year |
| Team, annual | `team-y` | $490 a year |
| Business, annual | `business-y` | $1,290 a year |

A customer's **billing period** is a month or a year, starting on the day they signed up. At the start of each period the invoicing job charges their card for the whole period, in advance.

## Payments

We don't store cards. A payment provider does, and we ask it to charge or refund a customer. Charges and refunds show up on the customer's card statement as separate lines. A refund takes 5 to 10 days to reach the customer's card.

The provider is reliable for charges. Its refunds service is slower, and at busy times about 2% of refund requests time out: we don't get an answer. The provider says a request that timed out was not carried out.

## Jobs that run on their own

- **Invoicing**, daily at 02:00 UTC: charges every customer whose new period starts today.
- **Dunning**, daily at 09:00 UTC: emails customers whose card was declined, and retries the charge after 3 days.
- **Reconciliation**, nightly: compares our list of invoices with the provider's list of charges and emails the finance team a report of any differences. It reads; it never charges or refunds anyone.

## Switch plan anytime (new)

Today a customer who wants another plan must wait until their period ends. The new feature lets them switch at any moment from the Billing page. They pay for the rest of the period at the new plan's price and get back the unused part of the old plan. Their period's dates don't change.

The code is in `planswitch/` (see this variant's README). It has been in a **beta** since 2 November with 140 customers who asked for it. Beta customers were all on monthly plans: the beta began before the Billing page could show annual plans.

The launch plan is to show the button to every customer, monthly and annual, on **Monday 23 November**.
