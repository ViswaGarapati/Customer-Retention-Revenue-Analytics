-- 11. Can a month-end snapshot predict an exit in the following month?
-- Compute LEAD before filtering active rows. The last month has no observed outcome.
WITH history AS (
    SELECT m.*, LEAD(closing) OVER (PARTITION BY id ORDER BY month) AS next_price
    FROM customer_month m
), attempts AS (
    SELECT invoice_id, MAX(attempt) - 1 AS retry, SUM(collected) = 0 AS unpaid
    FROM payment_attempt GROUP BY invoice_id
)
SELECT h.month, h.id, h.channel, h.age, h.closing / 100.0 AS price_inr,
       h.movement = 'contraction' AS downgrade, a.retry, a.unpaid,
       h.next_price = 0 AS exits_next_month
FROM history h
JOIN invoice i ON i.account_id = h.id AND i.month = h.month
JOIN attempts a ON a.invoice_id = i.id
WHERE h.closing > 0
ORDER BY h.month, h.id;
