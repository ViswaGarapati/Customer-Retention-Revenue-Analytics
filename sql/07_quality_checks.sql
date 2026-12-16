-- Foreign keys
PRAGMA foreign_key_check;

-- Consecutive reporting months
WITH periods AS (
    SELECT month, seq, LAG(month) OVER (ORDER BY seq) AS previous,
           ROW_NUMBER() OVER (ORDER BY seq) - 1 AS expected_seq
    FROM calendar
)
SELECT month FROM periods
WHERE month IS NULL OR month IS NOT date(month, 'start of month')
   OR (previous IS NOT NULL AND month IS NOT date(previous, '+1 month'))
   OR seq <> expected_seq;

-- Contracts start at signup
SELECT e.account_id, e.month
FROM contract_event AS e
LEFT JOIN account AS a ON a.id = e.account_id
WHERE a.id IS NULL OR e.month IS NULL OR e.month < a.joined
   OR (e.month = a.joined AND e.mrr_cents = 0);

-- Complete lifecycle
SELECT a.id, c.month
FROM account AS a
JOIN calendar AS c ON c.month >= a.joined
LEFT JOIN customer_month AS m ON m.id = a.id AND m.month = c.month
WHERE m.id IS NULL;

-- Opening to closing bridge
SELECT month, channel FROM bridge
WHERE opening + new_mrr + winback + expansion - contraction - churn <> closing;

-- Invoice per active contract
SELECT m.id, m.month
FROM customer_month AS m
LEFT JOIN invoice AS i ON m.id = i.account_id AND m.month = i.month
WHERE m.closing <> COALESCE(i.amount, 0);

-- No unmatched invoices
SELECT i.id
FROM invoice AS i
LEFT JOIN customer_month AS m ON i.account_id = m.id AND i.month = m.month
WHERE m.id IS NULL;

-- Valid attempt keys
SELECT invoice_id FROM payment_attempt
WHERE invoice_id IS NULL OR attempt IS NULL;

-- Retry integrity
-- A charge either fails or settles the invoice in full. A success ends retries.
SELECT i.id
FROM invoice AS i
LEFT JOIN payment_attempt AS p ON i.id = p.invoice_id
GROUP BY i.id
HAVING MIN(attempt) IS NOT 1 OR MAX(collected NOT IN (0, i.amount))
    OR (COUNT(attempt) > 1 AND MAX(CASE WHEN attempt = 1 THEN collected END) > 0);

-- Cash and invoice reconciliation
SELECT b.month, b.channel
FROM bridge AS b
LEFT JOIN collections AS c USING (month, channel)
WHERE b.ending_logos <> COALESCE(c.invoices, 0)
   OR b.closing <> COALESCE(c.billed, 0)
   OR c.collected + c.unpaid <> c.billed OR c.recovered > c.failed;

-- Stable cohort denominator
SELECT c.joined, c.channel
FROM cohorts AS c
JOIN cohorts AS b ON c.joined = b.joined AND c.channel = b.channel AND b.age = 0
WHERE c.cohort_size <> b.cohort_size OR b.active <> b.cohort_size;

-- Retention bounds and zero denominators
SELECT month, channel FROM monthly_kpi
WHERE grr < 0 OR grr > 1 OR grr > nrr OR logo_churn_rate NOT BETWEEN 0 AND 1
   OR (opening = 0) <> (nrr IS NULL) OR (opening = 0) <> (grr IS NULL)
   OR (starting_logos = 0) <> (logo_churn_rate IS NULL);
