# Explore the results

Download [dashboard.html](dashboard.html) with GitHub’s **Download raw file** button and open it in a browser. All data is embedded. The [six-month chart](revenue_drivers.svg) in the project README is generated from the same SQL results.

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

Currency in the database and CSV files is **integer paise**. Divide by 100 for rupees, including the legacy `mrr_cents` field. Rates in `monthly_kpi` are decimal fractions. The `nrr_impact_bps` column uses basis points. Months use the first calendar day as their label. Blank ratios have zero denominators. Six-month totals are blank until six consecutive months are available.

**Export CSV** in the dashboard combines monthly KPIs, growth, billing and first-exit counts for the chosen channel or all channels through the selected month. Use one cutoff for a snapshot. Summing cumulative first-exit counts or overlapping six-month totals across cutoffs will count the same customers or movements more than once.
