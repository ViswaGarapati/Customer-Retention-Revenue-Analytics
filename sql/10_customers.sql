-- 10. What did each customer contribute over twelve observed billing cycles?
-- Includes every signup old enough to observe M11, even those who left at M1.
-- Edit these illustrative acquisition costs (paise) and the margin to try a scenario.
WITH costs(channel, cac) AS (
    VALUES ('Organic', 200000), ('Paid search', 450000), ('Partner', 300000)
), terms(margin) AS (VALUES (0.70)),
settled AS (
    SELECT invoice_id, SUM(collected) AS paid FROM payment_attempt GROUP BY invoice_id
), performance AS (
    SELECT m.id, m.channel, m.joined, COUNT(*) AS months,
           SUM(COALESCE(s.paid, 0)) AS cash
    FROM customer_month m
    LEFT JOIN invoice i ON i.account_id = m.id AND i.month = m.month
    LEFT JOIN settled s ON s.invoice_id = i.id
    WHERE m.age BETWEEN 0 AND 11
    GROUP BY m.id, m.channel, m.joined
    HAVING COUNT(*) = 12
)
SELECT p.id, p.channel, p.joined, p.cash / 100.0 AS cash_inr,
       c.cac / 100.0 AS assumed_cac_inr,
       ROUND((p.cash * t.margin - c.cac) / 100.0, 2) AS contribution_after_cac_inr
FROM performance p JOIN costs c ON p.channel = c.channel CROSS JOIN terms t
ORDER BY p.id;
