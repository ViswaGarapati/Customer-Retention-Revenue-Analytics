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

## Three ways to measure retention

- **Point retention** counts who is active at a particular age, including customers who returned. Pool only cohorts observed at that age and divide total active customers by total eligible customers.
- **First-churn survival** estimates uninterrupted activity. At each age, multiply prior survival by one minus first exits divided by customers still at risk. The risk set excludes prior exits and accounts without follow-up to that age. Recent cohorts can contribute to early ages even if they have yet to reach month six.
- **The first-exit report** restricts every comparison to accounts with six months of follow-up. Its uninterrupted share can differ from the survival estimate because the eligible populations differ. For each channel and cutoff, `early_exits + later_exits + uninterrupted = eligible` and `uninterrupted + back_at_m6 = active_m6`.

Run `python3 investigate.py` from the project root for a summary. Queries 05 and 06 return all reporting cutoffs in SQL. The command prints their latest cutoff and converts rupee amounts from paise.
