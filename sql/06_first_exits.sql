-- 7. How early do customers first cancel, and how many return by month six?
-- Freeze each account's outcome at M6. A second exit never counts twice.
WITH outcomes AS (
    SELECT m6.month AS observed, m6.channel, m6.id, m6.closing > 0 AS active,
           MIN(CASE WHEN h.movement = 'churn' THEN h.age END) AS first_exit
    FROM customer_month AS m6
    JOIN customer_month AS h ON h.id = m6.id AND h.month <= m6.month
    WHERE m6.age = 6
    GROUP BY m6.month, m6.channel, m6.id, m6.closing
), batches AS (
    SELECT observed, channel, COUNT(*) AS eligible,
           COUNT(CASE WHEN first_exit BETWEEN 1 AND 3 THEN 1 END) AS early_exits,
           COUNT(CASE WHEN first_exit BETWEEN 4 AND 6 THEN 1 END) AS later_exits,
           SUM(first_exit IS NULL) AS uninterrupted,
           SUM(first_exit IS NOT NULL AND active) AS back_at_m6,
           SUM(active) AS active_m6
    FROM outcomes
    GROUP BY observed, channel
)
-- Each cutoff includes only cohorts whose sixth renewal was observable then.
-- A month with no new eligible cohort carries forward the prior counts.
SELECT c.month, b.channel, SUM(b.eligible) AS eligible,
       SUM(b.early_exits) AS early_exits, SUM(b.later_exits) AS later_exits,
       SUM(b.uninterrupted) AS uninterrupted, SUM(b.back_at_m6) AS back_at_m6,
       SUM(b.active_m6) AS active_m6
FROM batches AS b
JOIN calendar AS c ON c.month >= b.observed
GROUP BY b.channel, c.month
ORDER BY c.month DESC, b.channel;
