# SQL guide

To run the reports, open [retention.sqlite](../output/retention.sqlite) in DB Browser for SQLite, choose **Execute SQL** and run a statement from files 04–07. Each report is read-only and works independently. The first three files are for rebuilding an empty database.

| File | Purpose |
|---|---|
| [01_sources.sql](01_sources.sql) | Define the calendar, account, contract event, invoice and payment attempt tables. |
| [02_lifecycle.sql](02_lifecycle.sql) | Build monthly histories from effective dates. A change is valid from its date up to the next change, excluding that next date. |
| [03_marts.sql](03_marts.sql) | Create the revenue bridge, KPI, collection, cohort and first-churn views. |
| [04_investigation.sql](04_investigation.sql) | Reconcile MRR, compare month-six retention, estimate survival, count paid retries and compute twelve-month endpoint NRR. |
| [05_growth_drivers.sql](05_growth_drivers.sql) | Attribute the change in company NRR by channel and calculate six-month movements. |
| [06_first_exits.sql](06_first_exits.sql) | Separate first exits in months 1–3 and 4–6 from uninterrupted activity and returns. |
| [07_quality_checks.sql](07_quality_checks.sql) | Return offending keys for each failed check. A clean database returns no rows. |

## Follow one subscription

Run this query on the included database to see all seven types of monthly movement for account 900.

```sql
SELECT month, opening / 100.0 AS opening_inr,
       closing / 100.0 AS closing_inr, movement
FROM customer_month
WHERE id = 900
ORDER BY month;
```

The account cancels in December 2025. Four inactive months preserve its history. When the customer returns at ₹490 in May 2026, the ledger records a reactivation. The July upgrade adds ₹1,000 to existing monthly revenue.

## Three ways to measure retention

- **Point retention** counts who is active at a particular age, including customers who returned. Pool only cohorts observed at that age and divide total active customers by total eligible customers.
- **First-churn survival** estimates uninterrupted activity. At each age, multiply prior survival by one minus first exits divided by customers still at risk. The risk set excludes prior exits and accounts without follow-up to that age. Recent cohorts can contribute to early ages even if they have yet to reach month six.
- **The first-exit report** restricts every comparison to accounts with six months of follow-up. Its uninterrupted share can differ from the survival estimate because the eligible populations differ. For each channel and cutoff, `early_exits + later_exits + uninterrupted = eligible` and `uninterrupted + back_at_m6 = active_m6`.

Run `python3 investigate.py` from the project root for a summary. Queries 05 and 06 return all reporting cutoffs in SQL. The command prints their latest cutoff and converts rupee amounts from paise.

## Decision analysis

Use the included SQLite database as the source for the following statements.

| File | How to use it |
|---|---|
| [08_tenure.sql](08_tenure.sql) | Pool by months since signup. Sum cancellations and divide by summed opening customer-months. Divide each band's cancelled MRR by the total across all bands. |
| [09_cohort_cash.sql](09_cohort_cash.sql) | Inspect cash and bill totals at each age. Use only signup groups observed through the final age in your comparison. |
| [10_customers.sql](10_customers.sql) | Inspect first-year cash and after-CAC contribution for each fully observed signup, under the default assumptions. |
| [11_risk_features.sql](11_risk_features.sql) | Examine month-end features and the next-month target. October forecasts have a NULL target. |
| [12_plans.sql](12_plans.sql) | Contrast index searches with a scan. Run each EXPLAIN separately. |
| [13_append_month.sql](13_append_month.sql) | Run via [incremental.py](../incremental.py). It requires an attached source and a bound month. |

To reproduce the headline tenure comparison, wrap query 08 without its terminating semicolon in a CTE named `bands` and run the following outer query.

```sql
SELECT tenure, SUM(exposures) AS opening_customer_months,
       SUM(cancellations) AS cancellations,
       ROUND(100.0 * SUM(cancellations) / NULLIF(SUM(exposures),0), 2) AS churn_pct,
       SUM(lost_mrr) / 100.0 AS loss_inr,
       ROUND(100.0 * SUM(lost_mrr) / NULLIF(SUM(SUM(lost_mrr)) OVER (),0), 2) AS share_pct
FROM bands
WHERE channel = 'Paid search' AND month BETWEEN '2026-05-01' AND '2026-10-01'
GROUP BY tenure ORDER BY tenure;
```
