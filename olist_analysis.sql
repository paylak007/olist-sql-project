WITH customer_orders AS (
    SELECT cu.customer_unique_id,
           COUNT(DISTINCT o.order_id) AS n_orders
    FROM orders o
    JOIN customers cu ON o.customer_id = cu.customer_id
    WHERE o.order_status = 'delivered'
    GROUP BY cu.customer_unique_id
)
SELECT CASE WHEN n_orders = 1 THEN '1 order' ELSE '2+ orders' END AS segment,
       COUNT(*) AS customers,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS pct
FROM customer_orders
GROUP BY segment;