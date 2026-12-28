-- The incremental loader attaches the immutable source as src and binds :month.
-- A zero-price cancellation must override the earlier price, not fall through.
INSERT INTO main.customer_month (id,channel,joined,month,age,closing,opening,delta,movement)
WITH balances AS (
    SELECT a.id, a.channel, a.joined, c.month, c.seq - j.seq AS age,
           COALESCE(p.closing,0) AS opening, COALESCE(e.mrr_cents,p.closing) AS closing
    FROM src.account a JOIN src.calendar j ON j.month = a.joined
    JOIN src.calendar c ON c.month = :month AND a.joined <= c.month
    LEFT JOIN main.customer_month p ON p.id = a.id AND p.month = date(c.month,'-1 month')
    LEFT JOIN src.contract_event e ON e.account_id = a.id AND e.month = c.month
    WHERE (p.id IS NOT NULL OR a.joined = c.month)
      AND (e.mrr_cents IS NOT NULL OR p.closing IS NOT NULL)
)
SELECT id,channel,joined,month,age,closing,opening,closing-opening,
       CASE WHEN age=0 THEN 'new'
            WHEN opening=0 AND closing>0 THEN 'reactivation'
            WHEN opening>0 AND closing=0 THEN 'churn'
            WHEN closing>opening THEN 'expansion'
            WHEN closing<opening THEN 'contraction'
            WHEN closing>0 THEN 'renewal' ELSE 'inactive' END
FROM balances;
