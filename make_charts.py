"""Creates 4 charts for the Olist project from olist.db and saves them to ./charts/"""
import sqlite3
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

OUT = Path("charts")
OUT.mkdir(exist_ok=True)
conn = sqlite3.connect("olist.db")

BLUE, RED, GRAY = "#2563eb", "#dc2626", "#9ca3af"
plt.rcParams.update({
    "font.size": 11,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "grid.alpha": 0.25,
    "figure.dpi": 150,
})


def save(fig, name):
    fig.tight_layout()
    fig.savefig(OUT / name, bbox_inches="tight")
    plt.close(fig)
    print("saved", name)


# 1. Monthly orders and revenue (analysis window 2017-01 .. 2018-08)
monthly = pd.read_sql(
    """
    SELECT strftime('%Y-%m', o.order_purchase_timestamp) AS month,
           COUNT(DISTINCT o.order_id) AS orders,
           SUM(i.price) AS revenue
    FROM orders o
    JOIN order_items i ON o.order_id = i.order_id
    WHERE o.order_status = 'delivered'
      AND o.order_purchase_timestamp >= '2017-01-01'
      AND o.order_purchase_timestamp <  '2018-09-01'
    GROUP BY month ORDER BY month
    """,
    conn,
)
fig, ax = plt.subplots(figsize=(10, 4.8))
ax.plot(monthly["month"], monthly["revenue"] / 1000, color=BLUE, marker="o", linewidth=2)
ax.set_title("Monthly revenue grew ~2.4x, then plateaued in 2018", loc="left", fontweight="bold")
ax.set_ylabel("Revenue, thousand BRL (delivered orders)")
ax.set_xticks(range(0, len(monthly), 2))
ax.set_xticklabels(monthly["month"][::2], rotation=45, ha="right")
peak = monthly["revenue"].idxmax()
ax.annotate("Nov 2017 peak", (peak, monthly["revenue"][peak] / 1000),
            textcoords="offset points", xytext=(-10, 10), ha="right", color=BLUE)
save(fig, "01_monthly_revenue.png")

# 2. Late deliveries by month
delivery = pd.read_sql(
    """
    SELECT strftime('%Y-%m', order_purchase_timestamp) AS month,
           ROUND(100.0 * SUM(CASE WHEN order_delivered_customer_date > order_estimated_delivery_date
                                  THEN 1 ELSE 0 END) / COUNT(*), 1) AS late_pct
    FROM orders
    WHERE order_status = 'delivered'
      AND order_delivered_customer_date IS NOT NULL
      AND order_purchase_timestamp >= '2017-01-01'
      AND order_purchase_timestamp <  '2018-09-01'
    GROUP BY month ORDER BY month
    """,
    conn,
)
colors = [RED if v >= 14 else GRAY for v in delivery["late_pct"]]
fig, ax = plt.subplots(figsize=(10, 4.8))
ax.bar(delivery["month"], delivery["late_pct"], color=colors)
ax.set_title("Late deliveries spiked in Nov 2017 and Feb-Mar 2018", loc="left", fontweight="bold")
ax.set_ylabel("% of delivered orders that arrived late")
ax.set_xticks(range(0, len(delivery), 2))
ax.set_xticklabels(delivery["month"][::2], rotation=45, ha="right")
save(fig, "02_late_delivery_pct.png")

# 3. Review score: late vs on-time
reviews = pd.read_sql(
    """
    SELECT CASE WHEN o.order_delivered_customer_date > o.order_estimated_delivery_date
                THEN 'Late' ELSE 'On time' END AS delivery,
           ROUND(AVG(r.review_score), 2) AS avg_score
    FROM orders o
    JOIN order_reviews r ON o.order_id = r.order_id
    WHERE o.order_status = 'delivered'
      AND o.order_delivered_customer_date IS NOT NULL
    GROUP BY delivery
    ORDER BY delivery DESC
    """,
    conn,
)
fig, ax = plt.subplots(figsize=(6, 4.8))
bars = ax.bar(reviews["delivery"], reviews["avg_score"],
              color=[BLUE if d == "On time" else RED for d in reviews["delivery"]])
ax.bar_label(bars, fmt="%.2f", padding=3, fontweight="bold")
ax.set_ylim(0, 5)
ax.set_title("Late orders get much lower reviews", loc="left", fontweight="bold")
ax.set_ylabel("Average review score (1-5)")
save(fig, "03_review_score.png")

# 4. Retention
retention = pd.read_sql(
    """
    WITH c AS (
        SELECT cu.customer_unique_id, COUNT(DISTINCT o.order_id) AS n
        FROM orders o JOIN customers cu ON o.customer_id = cu.customer_id
        WHERE o.order_status = 'delivered'
        GROUP BY cu.customer_unique_id
    )
    SELECT CASE WHEN n = 1 THEN 'Bought once' ELSE 'Bought 2+ times' END AS segment,
           COUNT(*) AS customers
    FROM c GROUP BY segment ORDER BY customers DESC
    """,
    conn,
)
total = retention["customers"].sum()
fig, ax = plt.subplots(figsize=(6, 4.8))
bars = ax.bar(retention["segment"], retention["customers"] / total * 100, color=[BLUE, RED])
ax.bar_label(bars, fmt="%.1f%%", padding=3, fontweight="bold")
ax.set_ylim(0, 110)
ax.set_title("97% of customers never came back", loc="left", fontweight="bold")
ax.set_ylabel("% of customers")
save(fig, "04_retention.png")

conn.close()
