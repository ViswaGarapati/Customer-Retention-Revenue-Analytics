# Explore the results

[Open the live dashboard](https://viswagarapati.github.io/Customer-Retention-Revenue-Analytics/) or download [dashboard.html](dashboard.html) with GitHub’s **Download raw file** button and open it in a browser. All data is embedded. The [six-month chart](revenue_drivers.svg) in the project README is generated from the same SQL results.

The [SQLite database](retention.sqlite) contains the source tables, customer history and reporting views. [Queries 04–07](../sql/) run directly against this file. The growth and first-exit reports are standalone queries, so they do not require installing additional views.

## Export guide

| CSV | One row per | Key measures |
|---|---|---|
| [monthly_kpi](monthly_kpi.csv) | Month and channel | MRR movements, active customers, NRR, GRR and customer churn |
| [growth_drivers](growth_drivers.csv) | Month and channel | Existing MRR change, new and returning MRR, company NRR impact and six-month totals |
| [first_exits](first_exits.csv) | Reporting cutoff and channel with eligible signups | Cumulative counts of first cancellations and returns at month six |
| [collections](collections.csv) | Billing month and channel | Billed and collected amounts, unpaid balance, failed and recovered invoices |
| [cohorts](cohorts.csv) | Signup month, channel and observed age | Cohort size, active customers and retained MRR |
| [first_churn_risk](first_churn_risk.csv) | Channel and age | Customers still at risk of a first cancellation and first exits, through the final cutoff |

Currency in the database and the six original CSV files above is **integer paise**. Divide by 100 for rupees, including the legacy `mrr_cents` field. Rates in `monthly_kpi` are decimal fractions. The `nrr_impact_bps` column uses basis points. Months use the first calendar day as their label. Blank ratios have zero denominators. Six-month totals are blank until six consecutive months are available.

Overview’s **Export CSV** combines monthly KPIs, growth, billing and first-exit counts for the chosen channel or all channels through the selected month. Use one cutoff for a snapshot. Summing cumulative first-exit counts or overlapping six-month totals across cutoffs will count the same customers or movements more than once.

To reproduce the default Profitability view from [scenarios.csv](scenarios.csv), filter to `base = 1`. This leaves one row per channel. Compare `contribution_12_inr` for the observed first year and `npv_inr` for the discounted projection. Both already deduct acquisition cost.

## Decision exports

| File | Grain and units |
|---|---|
| [tenure.csv](tenure.csv) | Month, channel and age band. Exposures count opening accounts. MRR amounts in paise. Losses are positive magnitudes and existing change is signed. |
| [cohort_cash.csv](cohort_cash.csv) | Signup month, channel and age. Repeated original cohort size, monthly bills and collected cash in paise. |
| [scenarios.csv](scenarios.csv) | Channel and parameter combination. `base=1` selects the defaults. Money in rupees per signup, rates as fractions, payback in billing cycles. |
| [m6_intervals.csv](m6_intervals.csv) | Reporting cutoff and channel. Cumulative eligible signups, M6 activity and 95% Wilson limits. |
| [survival.csv](survival.csv) | Channel and age. Full-cutoff risk sets, first exits and Kaplan–Meier estimates with pointwise 95% intervals. |
| [comparisons.csv](comparisons.csv) | One statistical comparison. Signed differences are fractions. The first two statistics are z scores, followed by two chi-square statistics. |
| [experiment.csv](experiment.csv) | One prospective lift. Sample sizes per arm, monthly signup rate and approximate time to M6 in months. |
| [model_scores.csv](model_scores.csv) | Population, model and split. `precision_10` and `recall_10` refer to the top 10% of accounts each month. |
| [calibration.csv](calibration.csv) | Risk decile within a population's test set, ordered from lowest to highest probability. |
| [watchlist.csv](watchlist.csv) | One active account per population in October. Probability for November, monthly price and expected cancellation loss in INR. Activity fields are blank for the original population. Always include population in the key. |
| [risk_summary.csv](risk_summary.csv) | Population and channel or All. Expected exits sum probabilities. Exposure sums probability times price, in INR. Reviewed counts round up to 10% per selected group. |
| [quality.json](quality.json) | Successful build checks and source row counts. |

Only Overview exports the joined monthly results described above. Retention exports the selected tenure breakdown. Profitability exports the scenario on screen, with current assumptions. Churn risk exports the selected top 20 accounts. The two charts [revenue_drivers.svg](revenue_drivers.svg) and [tenure.svg](tenure.svg) are rebuilt from the same SQL outputs.
