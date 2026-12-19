-- Integer day ordinals. Only ledger entries actually available before application
-- day can contribute, even if the accounting date of a delayed posting is earlier.
WITH history AS (
    SELECT a.id, a.day, a.requested,
           SUM(l.inflow) AS income,
           SUM(l.outflow) AS spending,
           SUM(CASE WHEN l.day >= a.day - 30 THEN l.outflow ELSE 0 END) AS recent,
           AVG(l.failed) AS failures
    FROM applications AS a
    LEFT JOIN ledger AS l
        ON l.customer = a.customer
       AND l.day >= a.day - 90
       AND l.day < a.day
       AND l.available_day < a.day
    GROUP BY a.id, a.day, a.requested
)
SELECT id, day,
       3.0 * requested / NULLIF(income, 0) AS request_to_monthly_inflow,
       1.0 * spending / NULLIF(income, 0) AS outflow_to_inflow,
       1.0 * recent / NULLIF(spending, 0) AS recent_outflow_share,
       failures AS failed_payment_rate
FROM history
ORDER BY id;
