# Customer retention, revenue & profitability

**Which customers should a subscription business try to retain first?** In the last six months of this simulation, paid-search customers in months 1–3 cancelled at twice the monthly rate of customers in month 7 or later. Yet the older group accounted for **59.35% of cancelled monthly recurring revenue (MRR)**. The answer depends on whether the team wants to prevent early exits or protect revenue.

**[Open live dashboard](https://viswagarapati.github.io/Customer-Retention-Revenue-Analytics/)** · [Decision brief](CASE_STUDY.md) · [Offline dashboard](output/dashboard.html) · [SQL guide](sql/) · [Methods and data model](METHODS.md) · [Data dictionary](output/README.md)

This portfolio case follows **4,200 synthetic B2B accounts** across 34 months from January 2024 to October 2026. SQLite reconstructs 67,351 customer-month records from sparse contract changes. Python reconciles 50,811 bills, tests retention differences and evaluates next-month cancellation forecasts. All currency is INR.

![Paid search, May to October 2026. Early customers cancel at a higher rate. The largest share of lost MRR comes from month seven onward.](output/tenure.svg)

## Follow the decision

| Question | Evidence | Action to evaluate |
|---|---|---|
| Can revenue grow while existing customers spend less? | October MRR grew 4.90% to ₹41,98,420. Customers active at the start contributed a ₹28,160 decline. | Track [existing changes separately from new and returning MRR](sql/05_growth_drivers.sql). |
| Is the early gap explained by customer mix? | Paid-search M6 retention trails partners by 16.26 percentage points. The gap is 15.90 points after accounting for signup month and starting plan. | Pilot onboarding. Channel risks are built into the [simulator](simulate.py), so this comparison cannot establish what onboarding would change. |
| Can we run a conclusive test? | A five-point increase needs about 1,224 accounts per arm and 62 months including follow-up at the simulated signup pace. | Check cost, eligibility and adoption in a small pilot before committing to the [experiment](output/experiment.csv). |
| What could acquisition cost? | Paid-search first-year cash averaged ₹11,212 per eligible signup. At an assumed 70% contribution margin, first-year break-even CAC is about ₹7,849. | Replace hypothetical costs and vary margin and future cash decline in [the scenarios](output/scenarios.csv). |
| Who should we review next month? | The highest-risk 10% captured 19.35% of cancellations on future months of the original ledger. | Use the [review queue](output/watchlist.csv) to design a retention test. Risk estimates do not measure preventable loss. |

## Explore without installing software

[Explore the live dashboard](https://viswagarapati.github.io/Customer-Retention-Revenue-Analytics/) in your browser. For offline access, download [dashboard.html](output/dashboard.html) with GitHub’s **Download raw file** button and open it in a browser. It runs offline. Each view exports its own CSV.

1. **Overview** — Choose Paid search and switch from MRR to NRR. Compare growing sales with shrinking revenue from existing contracts.
2. **Retention** — Compare churn by tenure, first exits, returns, confidence intervals and the cohort heatmap. The October cutoff includes the experiment planner and survival estimates.
3. **Profitability** — Edit acquisition costs, margin and future cash decline. Compare one year of simulated receipts with the five-year projection. Reset restores the assumptions.
4. **Churn risk** — Inspect the October watchlist, held-out performance and calibration. Switch to the separate behaviour simulation to see how additional activity signals affect forecasting in that population.

## Run locally

The [SQLite database](output/retention.sqlite) and read-only SQL are included. The seven original reports need only Python 3.9+ with SQLite 3.25+. The extended workflow below uses Python 3.12.

```bash
python3 investigate.py
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python build.py
python -m unittest -v
```

A build runs 12 warehouse checks and a hand-calculated lifecycle, reconciles the new reports against every month and channel, and stages the results before replacing the exports. See the [quality report](output/quality.json) and [reproducibility notes](METHODS.md).

For an incremental SQL example, append September and October to a local history store. Repeating the same cutoff appends zero months.

```bash
python incremental.py 2026-09-01
python incremental.py 2026-10-01
```

## Project map

| Component | Files |
|---|---|
| Contracts, billing, customer-month history | [Source generator](simulate.py), [tables](sql/01_sources.sql), [lifecycle](sql/02_lifecycle.sql), [reporting views](sql/03_marts.sql) |
| Retention and revenue | [Reports](sql/04_investigation.sql), [channel changes](sql/05_growth_drivers.sql), [first exits](sql/06_first_exits.sql), [tenure](sql/08_tenure.sql) |
| Unit economics | [Cohort cash](sql/09_cohort_cash.sql), [customer contributions](sql/10_customers.sql), [assumptions](settings.json), [valuation](economics.py) |
| Statistics and prediction | [Inference](inference.py), [snapshot features](sql/11_risk_features.sql), [time-based model comparison](risk.py) |
| Delivery | [Build](build.py), [exports](reports.py), [dashboard template](dashboard.template.html), [interactive analysis](decisions.js) |

The baseline dataset, prices and original reports remain reproducible. Costs, margins, forecasts and the second simulation are illustrative. No advertising spend, intervention outcomes or real customer data were observed.
