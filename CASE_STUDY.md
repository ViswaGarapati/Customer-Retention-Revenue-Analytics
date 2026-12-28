# Paid-search MRR grew despite losses from existing customers

**October 2026 decision brief · Simulated B2B subscriptions · INR**

Investigate cancellations among established accounts and pilot assisted onboarding for new paid-search customers. This channel grew every month from May through October, but MRR from its opening customers fell in five of those six months. New contracts and win-backs added ₹3,15,390 over that period, offsetting ₹1,46,390 in losses from existing customers.

## Where to intervene

The paid-search channel recorded **₹2,60,890 of cancelled MRR** from May to October. Of this, ₹1,54,830 came from customers aged seven months or more. This is the sum of cancellation movements across the window, without counting a cancelled subscription again in every inactive month.

| Age since signup | Opening customer-months | Cancellation events | Monthly churn | MRR cancelled | Existing change after plan moves |
|---|---:|---:|---:|---:|---:|
| 1–3 months | 714 | 65 | 9.10% | ₹72,350 | −₹43,850 |
| 4–6 months | 574 | 29 | 5.05% | ₹33,710 | −₹6,210 |
| 7+ months | 2,634 | 117 | 4.44% | ₹1,54,830 | −₹96,330 |

Early customers cancel more often per exposure. The larger established group accounts for most of the money lost. Review its cancellation reasons and plan mix alongside any onboarding pilot. The data cannot say which cancellations are preventable. [Reproduce the tenure breakdown](sql/08_tenure.sql).

## October revenue bridge

The business ended October with **2,908 active customers** and **₹41,98,420 in monthly recurring revenue (MRR)**, up ₹1,96,290 or 4.90%. The customers already active on 1 October accounted for a ₹28,160 decline.

| October movement | Change in monthly INR |
|---|---:|
| Opening MRR | 40,02,130 |
| New subscriptions | +1,73,780 |
| Win-backs | +50,670 |
| Expansion | +1,14,000 |
| Contraction | −28,000 |
| Churn | −1,14,160 |
| Closing MRR | 41,98,420 |

Upgrades came within ₹160 of covering cancellations. Downgrades accounted for the other ₹28,000 of the shortfall. Net revenue retention (NRR) was 99.30% and gross revenue retention was 96.45%. Holding the opening base fixed, ₹28,160 of additional expansion or avoided losses would have brought NRR to 100%.

## Which channel explains the shortfall?

| Channel | Existing MRR change | New and returning | Net MRR change | Impact on company NRR |
|---|---:|---:|---:|---:|
| Paid search | −₹29,670 | +₹72,380 | +₹42,710 | −74.14 bp |
| Organic | −₹3,680 | +₹83,140 | +₹79,460 | −9.20 bp |
| Partner | +₹5,190 | +₹68,930 | +₹74,120 | +12.97 bp |
| **Company** | **−₹28,160** | **+₹2,24,450** | **+₹1,96,290** | **−70.36 bp** |

Each contribution divides that channel’s change from existing customers by company opening MRR of ₹40,02,130. A basis point is 0.01 percentage points. Rounding accounts for the small difference between the displayed contributions and their total. [Reproduce the breakdown](sql/05_growth_drivers.sql).

## When did customers leave?

Only customers who signed up by April 2026 had reached month six by the October cutoff. Both exit rates below use the full eligible group in that row. A customer can have several cancellations but only one first exit.

| Channel | Eligible | First exit in M1–3 | First exit in M4–6 | Back at M6 | Active at M6 |
|---|---:|---:|---:|---:|---:|
| Paid search | 970 | 194 (20.00%) | 107 (11.03%) | 19 | 688 (70.93%) |
| Organic | 1,493 | 181 (12.12%) | 120 (8.04%) | 18 | 1,210 (81.04%) |
| Partner | 835 | 78 (9.34%) | 35 (4.19%) | 6 | 728 (87.19%) |

Of the 970 paid-search customers, 669 stayed continuously and 19 returned by month six. That gives 688 active customers, a retention rate 16.26 percentage points below partners. The gap in early cancellations versus partners was **10.66 percentage points**. The [snapshot query](sql/06_first_exits.sql) freezes outcomes at month six, so a later return cannot change this comparison.

A separate [twelve-month comparison](sql/04_investigation.sql) follows only customers active in October 2025. By October 2026 those customers retained 76.51% of starting MRR for paid search, 92.01% for organic and 113.59% for partners. This measure includes upgrades and returns among the starting customers.

## What did billing contribute?

Across the full 34 months, 2,781 of 50,811 invoices failed on the first charge. Retries recovered **1,869 invoices (67.21%) worth ₹25,02,310**. The remaining 912 represented ₹12,49,880 in unpaid bills.

Paid search had the highest initial failure rate (8.55% versus 4.38% for organic and 4.45% for partner) and the highest retry recovery rate (69.55%). Investigate first-charge failures separately from subscription churn. A failed charge does not automatically cancel a contract in this simulation.

## What could each channel afford to spend?

| Original channel | Mean cash M0–M6 | Signups through M11 | First-year cash per signup | Assumed CAC | First-year contribution after CAC |
|---|---:|---:|---:|---:|---:|
| Organic | ₹6,835 | 1,176 | ₹11,498 | ₹2,000 | ₹6,048 |
| Paid search | ₹6,695 | 761 | ₹11,212 | ₹4,500 | ₹3,349 |
| Partner | ₹6,879 | 662 | ₹12,439 | ₹3,000 | ₹5,707 |

The seven-cycle and twelve-cycle comparisons each use their own fully observed signup groups, including cancelled accounts. At an illustrative 70% contribution margin, organic ranks first on 12-cycle contribution after acquisition despite lower retention than partner. Real costs could reverse that ranking. The [scenario grid](output/scenarios.csv) varies costs, margins and projected cash decline.

**What would change the ranking?** Partner signups generated about ₹941 more first-year cash each. At a 70% margin, that supports ₹659 more in acquisition cost. With organic CAC at ₹2,000, the channels tie at a partner CAC of about **₹2,659**. At the assumed ₹3,000, organic leads by ₹341 per signup.

## Can risk scores help?

In the held-out June–October renewals, the top 10% by predicted risk captured 19.35% of 429 cancellations in the original ledger. Only 6.31% of flagged accounts cancelled. Measure the cost of false alarms before funding any retention programme. The separate behaviour simulation is a sensitivity exercise with deliberately informative usage and support signals. [Model results](output/model_scores.csv) include the validation comparisons and frozen test results.

## Proposed test and limits

Paid-search M6 retention was 70.93% (95% Wilson interval 67.99%–73.70%). Its deficit relative to partners was 16.26 points before adjustment and 15.90 points after accounting for plan and signup month (95% interval for the adjusted deficit 12.25–19.56 points).

At 43.7 signups per month, detecting an increase from 70.93% to 75.93% with 80% power and two-sided 5% significance requires about 1,224 customers per group. Recruitment plus M6 follow-up would take roughly 62 months. Start with a cost and adoption pilot. Reassess eligible traffic and the smallest worthwhile effect before launching a definitive test. [See the planning assumptions](METHODS.md).

Randomly assign new paid-search accounts to standard onboarding or assisted setup during the first month. Compare the share active at month six across all assigned accounts once both groups have complete follow-up. Track first cancellations through month three as an early signal and support cost per assigned account as a guardrail.

Channel-specific churn and payment failure rates are [simulation inputs](simulate.py). These comparisons cannot identify the effect of onboarding or justify moving acquisition budget without real customer mix, margins and acquisition costs. Each customer has one monthly contract, full-month billing and at most one retry. The model omits taxes, refunds, partial settlements and annual contracts.

Run `python3 investigate.py` from the project root to reproduce all seven analyses.
