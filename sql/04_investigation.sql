-- 1. Did the opening customer base grow?
-- Sum money before dividing across channels.
SELECT month,
       SUM(opening) / 100.0 AS opening_inr,
       SUM(closing) / 100.0 AS closing_inr,
       SUM(new_mrr) / 100.0 AS new_inr,
       SUM(expansion) / 100.0 AS expansion_inr,
       SUM(winback) / 100.0 AS winback_inr,
       SUM(contraction) / 100.0 AS contraction_inr,
       SUM(churn) / 100.0 AS churn_inr,
       SUM(ending_logos) AS active_accounts,
       ROUND(100.0 * SUM(opening - churn - contraction + expansion)
             / NULLIF(SUM(opening), 0), 2) AS nrr_pct,
       ROUND(100.0 * SUM(opening - churn - contraction)
             / NULLIF(SUM(opening), 0), 2) AS grr_pct
FROM bridge
WHERE month = (SELECT MAX(month) FROM calendar)
GROUP BY month;

-- 2. Which channels retain customers at month six, including win-backs?
SELECT channel, SUM(cohort_size) AS eligible, SUM(active) AS still_active,
       ROUND(100.0 * SUM(active) / SUM(cohort_size), 2) AS m6_point_retention_pct
FROM cohorts
WHERE age = 6
GROUP BY channel
ORDER BY m6_point_retention_pct DESC;

-- 3. How long do customers stay without a break?
-- Exclude previous exits and accounts with insufficient follow-up at each age.
WITH RECURSIVE survival(channel, age, probability) AS (
    SELECT DISTINCT channel, 0, 1.0 FROM account
    UNION ALL
    SELECT s.channel, r.age, s.probability * (1.0 - 1.0 * r.first_churns / r.at_risk)
    FROM survival AS s
    JOIN first_churn_risk AS r ON r.channel = s.channel AND r.age = s.age + 1
)
SELECT channel, age, ROUND(100 * probability, 2) AS uninterrupted_survival_pct
FROM survival
WHERE age IN (3, 6, 12)
ORDER BY channel, age;

-- 4. Is unpaid cash driven by more failures or lower recovery?
-- Aggregate retries separately so they never multiply invoice or failure counts.
WITH billing AS (
    SELECT channel, SUM(invoices) AS invoices, SUM(failed) AS failures,
           SUM(recovered) AS recoveries, SUM(unpaid) AS unpaid
    FROM collections
    GROUP BY channel
), retries AS (
    SELECT a.channel, SUM(p.collected) AS retry_cash
    FROM payment_attempt AS p
    JOIN invoice AS i ON i.id = p.invoice_id
    JOIN account AS a ON a.id = i.account_id
    WHERE p.attempt = 2
    GROUP BY a.channel
)
SELECT channel, invoices, failures AS initial_failures,
       ROUND(100.0 * failures / invoices, 2) AS failure_pct, recoveries,
       ROUND(100.0 * recoveries / NULLIF(failures, 0), 2) AS recovery_pct,
       COALESCE(retry_cash, 0) / 100.0 AS recovered_inr,
       unpaid / 100.0 AS unpaid_inr
FROM billing LEFT JOIN retries USING (channel)
ORDER BY unpaid_inr DESC;

-- 5. What happened to the accounts active a year ago?
-- This fixed population includes returning customers with an intervening gap.
WITH anchor AS (
    SELECT MAX(month) AS finish, date(MAX(month), '-12 months') AS start
    FROM calendar
)
SELECT b.channel, COUNT(*) AS opening_customers,
       SUM(b.closing) / 100.0 AS opening_inr,
       SUM(e.closing) / 100.0 AS endpoint_inr,
       ROUND(100.0 * SUM(e.closing) / SUM(b.closing), 2) AS endpoint_nrr_pct
FROM anchor
JOIN customer_month AS b ON b.month = anchor.start AND b.closing > 0
JOIN customer_month AS e ON e.id = b.id AND e.month = anchor.finish
GROUP BY b.channel
ORDER BY b.channel;
