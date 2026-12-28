-- 12. Run each EXPLAIN independently. SQLite may choose different plans by version.
EXPLAIN QUERY PLAN
SELECT month, closing FROM customer_month WHERE id = 900 ORDER BY month;

EXPLAIN QUERY PLAN
SELECT SUM(closing) FROM customer_month
WHERE month = '2026-10-01' AND channel = 'Paid search';

-- Applying a function to the indexed date can prevent a direct month lookup.
EXPLAIN QUERY PLAN
SELECT SUM(closing) FROM customer_month
WHERE substr(month, 1, 7) = '2026-10' AND channel = 'Paid search';
