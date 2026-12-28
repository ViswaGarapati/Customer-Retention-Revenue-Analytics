# Methods and reproducibility

## From an event to a monthly balance

```mermaid
erDiagram
    ACCOUNT ||--|{ CONTRACT_EVENT : changes
    CALENDAR ||--o{ CONTRACT_EVENT : dates
    ACCOUNT ||--|{ CUSTOMER_MONTH : generates
    CALENDAR ||--o{ CUSTOMER_MONTH : dates
    CUSTOMER_MONTH ||--o| INVOICE : bills
    INVOICE ||--|{ PAYMENT_ATTEMPT : receives
```

The diagram shows logical relationships. The invoice joins the customer history on account and month. Each price change applies from its effective month up to, but excluding, the next event. `LEAD` locates that end. A calendar join preserves months at zero. `LAG` gets the previous closing price. New, reactivated, churned, expanded, contracted, renewed and inactive rows are mutually exclusive.

Prices are integer paise, even in the legacy `mrr_cents` column. A positive price means an active contract. Each active month generates a bill for the entire price. Payment attempts are collapsed per invoice before joining, so a retry never multiplies the bill. There are no refunds, partial settlements or delayed payments.

Monthly NRR divides opening MRR plus upgrades less downgrades and cancellations by opening MRR. GRR excludes upgrades. Both exclude new and returning accounts. Channel impact in basis points divides its existing change by **company** opening MRR and multiplies by 10,000. Zero denominators produce missing rates. Always pool sums before dividing.

## Retention and uncertainty

- Signup is M0. M6 point retention counts active accounts, including returns, among everyone observed through M6. The October cutoff includes signups through April 2026. First exits and returns are frozen at that age.
- Tenure bands use months since original signup. An account active at the start of a month contributes one exposure. A cancellation removes its opening price. Rates pool exits over exposures. This counts events, including repeat exits, across a changing base. It answers a different question from first-exit survival.
- The Kaplan–Meier estimate multiplies conditional survival factors through each age. Partial follow-up contributes only observed risk sets. The first cancellation removes an account permanently. Pointwise 95% intervals use Greenwood variance on the log-log scale. This assumes non-informative censoring. Degenerate endpoints are displayed at the boundary.
- Wilson intervals describe each eligible M6 proportion. A two-sided pooled two-proportion z-test compares paid search with partner. The unadjusted difference interval uses separate sample variances. Pearson's chi-square compares all three channels. A two-sided log-rank test compares paid search with partner through M6, using the hypergeometric variance for tied exits.
- For the adjusted comparison, regress activity at M6 on channel, starting-price indicators and signup-month indicators. The linear probability model uses one row per eligible account, partner as the reference, HC1 sandwich standard errors and normal intervals. The paid-search coefficient is a probability difference. These are exploratory comparisons with no multiplicity adjustment. They describe the seeded simulation.
- Experiment sizing uses an equal-allocation normal approximation for two independent proportions, 80% power and two-sided 5% alpha. The baseline is 688/970. Recruitment assumes every paid-search signup during the last six months would be eligible at the same future rate, with no attrition. The duration includes six months after the last enrolment. Costs, minimum worthwhile effect and operational capacity should inform the design.

### Why three paid-search rates differ at month six

Of the 970 signups with six months of follow-up, 669 stayed active throughout (68.97%). Another 19 cancelled and returned by M6, bringing point retention to 688 / 970 (70.93%). The [survival estimate](output/survival.csv) is 68.39%. It also uses earlier months from newer cohorts while those customers are still at risk, so its denominator changes with age.

## From receipts to unit economics

The cohort cash query aggregates settled payments by original signup month, channel and age. For a 12-cycle comparison, require observation from M0 to M11 and retain zero months. Sum cash by age and divide each age by the **same original signup count**. M0–M6 uses seven cycles and its own eligible population.

[Settings](settings.json) provide example per-signup CAC of ₹2,000 organic, ₹4,500 paid search and ₹3,000 partner. The margin is 70%, the effective annual discount rate is 12%, and the monthly cash decline is 5%. None was estimated from the ledger.

1. Multiply first-year cash by margin and subtract CAC to obtain contribution after acquisition. Break-even CAC equals that first-year contribution before deducting CAC. Payback is the first cycle in which undiscounted cumulative contribution covers CAC. A blank indicates no payback in twelve cycles.
2. For ages 0–11 use observed simulated receipts per original signup. For ages 12–59 use the mean of ages 9–11 multiplied by `(1 − monthly decline)^(age − 11)`. This already models cash erosion. Applying an additional churn factor would count it twice.
3. Multiply each receipt by margin and discount by `(1 + annual rate)^(−age / 12)`. Signup is time zero. The sum is a **five-year CLV proxy** before acquisition. The residual value after cycle 60 is set to zero. Divide by CAC for CLV/CAC, or subtract CAC to get net present value. The ratio is undefined at zero CAC.
4. [Scenarios](output/scenarios.csv) vary margin, decline and CAC. Compare changes within each channel before considering any budget decision. The standalone [customer-level SQL](sql/10_customers.sql) includes the default assumptions directly for use in DB Browser. Edit those literals alongside the JSON if changing the published defaults. Company overhead and taxes are excluded.

## One-month-ahead risk

The original model uses active accounts at month end, plan price, acquisition source, age, downgrade, retry and unpaid status. The outcome is a zero price next month. Rows with no next month are score-only. IDs and future outcomes never enter the feature matrix.

| Snapshot dates | Outcome dates | Role |
|---|---|---|
| Jan 2024 – Nov 2025 | Feb 2024 – Dec 2025 | Fit preprocessing and models |
| Dec 2025 – Apr 2026 | Jan – May 2026 | Choose highest average precision |
| May – Sep 2026 | Jun – Oct 2026 | Evaluate the frozen winner |
| Oct 2026 | Nov 2026 | Score without labels |

Accounts can recur over time, as in monthly renewals. This measures future renewal prediction within a business. Performance on completely new accounts is a separate question. The October forecast uses the same fitted model as the holdout evaluation.

Compare standardized logistic regression, a random forest and histogram gradient boosting. The second population starts from the same signup schedule and initial plan mix but follows new paths. Persistent hidden customer fit and changing engagement generate days active, usage drops and ticket counts. Those signals influence future churn by design. Models with and without activity compete on this population. Never pool its accounts with the original ledger or interpret differences across simulations as a treatment effect.

Average precision summarizes the precision-recall curve. ROC AUC measures ranking, and Brier score measures squared probability error. For each test snapshot rank accounts by probability, take the top 10% rounded up, and pool predictions across months. Precision is the fraction of flags that exit, recall is the fraction of exits flagged, and lift divides precision by the overall exit rate. The calibration table compares predictions and outcomes by score decile. Risk ranks use a stable account-ID tiebreak. The queue prioritizes probability. Expected cancelled MRR sums price times probability and excludes downgrades, recoveries and any outreach effect.

## Rebuilding and checking

The core reports and incremental loader use Python's standard library. Install [the pinned analysis packages](requirements.txt) for the full build. The fixed seeds are 1927 for the original paths and 673 for the behaviour simulation and estimators. Last digits of fitted scores and database file bytes can differ across platforms.

The incremental example reads the original source read-only and writes a separate local customer-month store. It appends closed months in one transaction and verifies row counts. Backdated edits require a fresh destination. Tests compare all 67,351 rows with the full window-function rebuild.

[Query plans](sql/12_plans.sql) show the composite key serving a customer's chronological history and the month/channel index serving a period slice. On the reference build, applying `substr` to the month changes an indexed search to a scan. Prefer a direct date filter. Plans are SQLite-version dependent.

To check a browser locally, run `python -m pip install playwright`, `python -m playwright install chromium` and `python browser_check.py`. The smoke test exercises four views, mobile widths, filters, scenario reset and a CSV download.
