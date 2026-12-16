-- 6. Which channels grew while losing MRR from their opening customers?
-- One row per month and channel. Amounts are signed paise.
WITH changes AS (
    SELECT month, channel,
           expansion - contraction - churn AS existing_delta,
           new_mrr + winback AS added_mrr,
           closing - opening AS net_change,
           SUM(opening) OVER (PARTITION BY month) AS company_opening
    FROM bridge
), rolling AS (
    SELECT *,
           COUNT(*) OVER trailing = 6
               AND MIN(month) OVER trailing = date(month, '-5 months') AS complete,
           SUM(existing_delta) OVER trailing AS existing_total,
           SUM(net_change) OVER trailing AS net_total,
           SUM(existing_delta < 0) OVER trailing AS declines
    FROM changes
    WINDOW trailing AS (
        PARTITION BY channel ORDER BY month ROWS BETWEEN 5 PRECEDING AND CURRENT ROW
    )
)
SELECT month, channel, existing_delta, added_mrr, net_change,
       -- Contributions add to the difference between company NRR and 100%.
       10000.0 * existing_delta / NULLIF(company_opening, 0) AS nrr_impact_bps,
       -- Sum monthly flows with a changing opening base. Hide incomplete windows.
       CASE WHEN complete THEN existing_total END AS existing_delta_6m,
       CASE WHEN complete THEN net_total END AS net_change_6m,
       CASE WHEN complete THEN declines END AS declining_months_6m
FROM rolling
ORDER BY month DESC, channel;
