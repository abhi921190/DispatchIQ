-- At 08:00, one booked order has multiple item lines and one hub snapshot.
WITH baskets AS (
 SELECT order_id, sum(qty) units, sum(qty * price_inr) value_inr
 FROM items GROUP BY order_id
)
SELECT o.*, b.units, b.value_inr, h.backlog, h.staff,
       h.backlog / h.staff AS load, o.km / o.promise_days AS pace,
       dayofweek(o.booked) IN (0,6) AS weekend
FROM orders o JOIN baskets b USING(order_id)
JOIN hubs h USING(booked,hub)
ORDER BY booked,order_id
