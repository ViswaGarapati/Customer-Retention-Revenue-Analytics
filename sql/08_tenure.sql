-- 8. Which customer ages account for lost MRR? Only opening contracts can cancel.
-- Age counts months since the original signup, including any inactive spells.
WITH exposure AS (
    SELECT month, channel, CASE WHEN age <= 3 THEN '1-3'
            WHEN age <= 6 THEN '4-6' ELSE '7+' END AS tenure,
           opening, movement, delta
    FROM customer_month WHERE opening > 0
)
SELECT month, channel, tenure, COUNT(*) AS exposures, SUM(opening) AS opening,
       SUM(movement = 'churn') AS cancellations,
       SUM(CASE WHEN movement = 'churn' THEN opening ELSE 0 END) AS lost_mrr,
       SUM(CASE WHEN movement = 'contraction' THEN -delta ELSE 0 END) AS contraction,
       SUM(CASE WHEN movement = 'expansion' THEN delta ELSE 0 END) AS expansion,
       SUM(delta) AS existing_change
FROM exposure
GROUP BY month, channel, tenure
ORDER BY month, channel, tenure;
