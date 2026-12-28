-- 9. How much cash did each signup cohort generate at each age?
-- Keep inactive customers at zero. Pre-aggregate payments to avoid multiplying bills.
WITH settled AS (
    SELECT invoice_id, SUM(collected) AS paid
    FROM payment_attempt GROUP BY invoice_id
)
SELECT m.joined, m.channel, m.age, m.month, COUNT(*) AS signups,
       SUM(m.closing) AS billed, SUM(COALESCE(s.paid, 0)) AS cash
FROM customer_month m
LEFT JOIN invoice i ON i.account_id = m.id AND i.month = m.month
LEFT JOIN settled s ON s.invoice_id = i.id
GROUP BY m.joined, m.channel, m.age, m.month
ORDER BY m.joined, m.channel, m.age;
