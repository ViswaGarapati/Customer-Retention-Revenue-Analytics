# Customer Retention & Revenue Analytics

**Can subscription revenue grow while existing customers spend less?** In October 2026, new and returning customers added ₹2,24,450 in monthly recurring revenue (MRR). MRR from customers active at the start of the month fell by ₹28,160. The business still grew **4.90%** to **₹41,98,420**.

This SQLite case study follows 4,200 simulated B2B customers across 34 months, 67,351 customer-months and 50,811 invoices. All amounts are in INR.

[Decision brief](CASE_STUDY.md) · [Offline dashboard](output/dashboard.html) · [SQL analyses](sql/) · [Data exports](output/)

![From May to October 2026, paid search grew by ₹1,69,000 while its monthly changes from existing customers totalled negative ₹1,46,390. Partner grew on both measures.](output/revenue_drivers.svg)

Paid search grew in each of the six months shown, yet MRR from its existing customers fell in five. The [first-cancellation analysis](sql/06_first_exits.sql) shows where to investigate. Among customers with six months of follow-up, **20.00%** of paid-search signups first cancelled in months 1–3, compared with **9.34%** for partners. The simulator sets different churn probabilities by channel. These results motivate an onboarding experiment but cannot establish its effect.

## Explore the results

- **In a browser**, download [dashboard.html](output/dashboard.html) using GitHub’s **Download raw file** button and open it locally. Select **Paid search** and switch from **MRR** to **NRR** to compare revenue growth with retention. Change the cutoff month to see only outcomes observable by then. The file works offline.
- **In SQLite**, open [retention.sqlite](output/retention.sqlite) and run any report in [04](sql/04_investigation.sql), [05](sql/05_growth_drivers.sql) or [06](sql/06_first_exits.sql). The [12 quality checks](sql/07_quality_checks.sql) each return zero rows on a valid build.
- **In a terminal**, run the commands below from the repository root. Python 3.9+ with SQLite 3.25+ is sufficient. All dependencies are in the standard library. On Windows, use `py` in place of `python3`.

```bash
python3 investigate.py   # Run all seven reports against the included database
python3 -m unittest -v   # Check edge cases and match the published results
python3 build.py         # Optional. Rebuild the database, six CSVs, chart and dashboard
```

## How the SQL works

| Question | Method | Result |
|---|---|---|
| What changed each month? | [LEAD and LAG](sql/02_lifecycle.sql) expand sparse contract changes into continuous histories, including months with zero MRR. | One movement per customer and month |
| Does the revenue bridge reconcile? | [Conditional aggregation](sql/03_marts.sql) separates upgrades, downgrades, churn, acquisition and win-backs. | [Monthly KPIs](output/monthly_kpi.csv) |
| Do customers stay or return? | [Cohorts and recursive survival estimates](sql/04_investigation.sql) distinguish activity at a given age from time to first exit. | [Cohorts](output/cohorts.csv) and [risk sets](output/first_churn_risk.csv) |
| How much cash did retries recover? | [Invoice-level aggregation](sql/03_marts.sql) prevents a retry from counting a second bill. | [Collections](output/collections.csv) |
| Which channels explain the gap from 100% NRR? | [Window functions](sql/05_growth_drivers.sql) calculate company-weighted contributions and require six consecutive months for rolling totals. | [Growth drivers](output/growth_drivers.csv) |
| When did customers first cancel? | [Month-six snapshots](sql/06_first_exits.sql) fix each customer’s outcome before pooling eligible cohorts. | [First exits](output/first_exits.csv) |

## Metric definitions

| Metric | Calculation |
|---|---|
| Closing MRR | Opening MRR + new + win-backs + expansion − contraction − churn |
| Net revenue retention (NRR) | (Opening + expansion − contraction − churn) / opening |
| Gross revenue retention (GRR) | (Opening − contraction − churn) / opening |
| Channel impact in basis points | 10,000 × channel change from existing customers / company opening MRR |
| Monthly customer churn | Customers lost / active customers at the start of the month |
| Month-six point retention | Customers active at month six, including returns / all customers observed through month six |
| Twelve-month endpoint NRR | Current MRR of customers active a year ago / their MRR a year ago, including any returns within that group |

Sum amounts or counts before dividing across channels. A zero denominator produces `NULL`. Monthly NRR excludes signups and win-backs. Six-month totals sum the changes from each month’s opening customers, so the population can change each month.

The [fixed-seed simulator](simulate.py) generates the source facts. [build.py](build.py) stages the results, checks a [hand-calculated lifecycle](validate.py) and runs the SQL checks before replacing outputs. [Regression tests](test_analytics.py) cover repeated cancellations, late returns, incomplete windows, failed charges and reconciliation to the decision brief. See [export definitions](output/README.md) for units and reporting periods.
