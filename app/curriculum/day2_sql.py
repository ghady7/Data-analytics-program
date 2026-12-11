"""Day 2: Intermediate-to-Advanced SQL Mastery."""

from __future__ import annotations


def get_day2() -> dict:
    return {
        "day": 2,
        "title": "Advanced SQL Mastery",
        "subtitle": "CTEs, Window Functions, MoM Growth, Anti-Joins, Deduplication & Bug Fixing",
        "estimated_hours": "2.5–3.0 hrs",
        "focus_tools": ["sql"],
        "revision_brief": {
            "overview": (
                "Today moves past basic joins and GROUP BY into production analytical SQL: multi-CTE pipelines, "
                "window frames (`ROWS BETWEEN`), `LAG`/`DENSE_RANK`, anti-joins for churn detection, "
                "deduplicating messy staging tables (`raw_orders_messy`), and spotting silent join fan-out bugs."
            ),
            "key_concepts": [
                "CTEs + Window Functions: Filter window rankings by wrapping them in a CTE (`WHERE rnk <= 2`).",
                "Frame Clauses: `SUM(rev) OVER (ORDER BY month ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)` for running totals; `ROWS BETWEEN 2 PRECEDING AND CURRENT ROW` for 3-period moving averages.",
                "Anti-Joins: `LEFT JOIN ... ON ... AND <right_filter> WHERE right.pk IS NULL` (never put the right filter in `WHERE`!).",
                "Deduplication: `ROW_NUMBER() OVER (PARTITION BY natural_key ORDER BY updated_at DESC)` where `rn = 1`.",
            ],
            "common_traps": [
                "Join Fan-Out: Summing `fact_orders.shipping_cost` AFTER joining `fact_order_items` multiplies shipping_cost by the number of items!",
                "Putting a `LEFT JOIN` filter in `WHERE` silently converts it into an `INNER JOIN`.",
                "Dividing integers or dividing by zero in MoM % without `NULLIF(prev_rev, 0)`.",
            ],
        },
        "challenges": [
            {
                "id": "d2_c1_window_rank",
                "day": 2,
                "order": 1,
                "tool": "sql",
                "category": "core",
                "difficulty": "Intermediate",
                "title": "CTEs & DENSE_RANK: Top 2 Products per Category",
                "estimated_mins": 18,
                "business_scenario": "Merchandising wants the top 2 highest-revenue products inside each product category (Completed orders only).",
                "instructions": (
                    "1. Join `fact_order_items`, `fact_orders`, and `dim_products` (`status = 'Completed'`).\n"
                    "2. Aggregate `total_revenue` (`ROUND(SUM(line_revenue), 2)`) per `category` and `product_name`.\n"
                    "3. Rank products within each `category` using `DENSE_RANK() OVER (PARTITION BY category ORDER BY SUM(line_revenue) DESC)` as `cat_rank`.\n"
                    "4. Keep only `cat_rank <= 2`. Return columns: `category`, `product_name`, `total_revenue`, `cat_rank`.\n"
                    "Sort by `category` ASC, `cat_rank` ASC."
                ),
                "starter_code": "-- Output columns: category, product_name, total_revenue, cat_rank\nWITH prod_rev AS (\n  \n)\n",
                "reference_code": (
                    "WITH prod_rev AS (\n"
                    "  SELECT\n"
                    "    p.category,\n"
                    "    p.product_name,\n"
                    "    ROUND(SUM(oi.line_revenue), 2) AS total_revenue,\n"
                    "    DENSE_RANK() OVER (PARTITION BY p.category ORDER BY SUM(oi.line_revenue) DESC) AS cat_rank\n"
                    "  FROM fact_order_items oi\n"
                    "  JOIN fact_orders o ON oi.order_id = o.order_id\n"
                    "  JOIN dim_products p ON oi.product_id = p.product_id\n"
                    "  WHERE o.status = 'Completed'\n"
                    "  GROUP BY p.category, p.product_name\n"
                    ")\n"
                    "SELECT category, product_name, total_revenue, cat_rank\n"
                    "FROM prod_rev\n"
                    "WHERE cat_rank <= 2\n"
                    "ORDER BY category ASC, cat_rank ASC;"
                ),
                "order_sensitive": True,
                "required_patterns": [(r"DENSE_RANK\s*\(", "Use DENSE_RANK() OVER (PARTITION BY ...)")],
                "hints": [
                    "Window functions execute AFTER GROUP BY, so you can put DENSE_RANK() OVER (PARTITION BY p.category ORDER BY SUM(oi.line_revenue) DESC) directly inside the aggregated CTE.",
                    "In the outer SELECT, filter WHERE cat_rank <= 2 and ORDER BY category ASC, cat_rank ASC.",
                    (
                        "WITH prod_rev AS (\n"
                        "  SELECT p.category, p.product_name, ROUND(SUM(oi.line_revenue), 2) AS total_revenue,\n"
                        "         DENSE_RANK() OVER (PARTITION BY p.category ORDER BY SUM(oi.line_revenue) DESC) AS cat_rank\n"
                        "  FROM fact_order_items oi\n"
                        "  JOIN fact_orders o ON oi.order_id = o.order_id\n"
                        "  JOIN dim_products p ON oi.product_id = p.product_id\n"
                        "  WHERE o.status = 'Completed'\n"
                        "  GROUP BY p.category, p.product_name\n"
                        ")\n"
                        "SELECT category, product_name, total_revenue, cat_rank\n"
                        "FROM prod_rev WHERE cat_rank <= 2 ORDER BY category ASC, cat_rank ASC;"
                    ),
                ],
                "explanation": "SQL forbids window functions in WHERE; computing the rank inside a CTE and filtering in the outer query is the standard portable pattern (works in Postgres, T-SQL, and DuckDB).",
            },
            {
                "id": "d2_c2_running_ma",
                "day": 2,
                "order": 2,
                "tool": "sql",
                "category": "core",
                "difficulty": "Intermediate",
                "title": "Window Frames: 2024 Running Total & 3-Month Moving Avg",
                "estimated_mins": 20,
                "business_scenario": "Finance tracks 2024 monthly Completed revenue alongside cumulative YTD revenue and a 3-month smoothed trend.",
                "instructions": (
                    "1. Join `fact_orders`, `fact_order_items`, and `dim_date` (`status = 'Completed'` AND `d.year = 2024`).\n"
                    "2. Aggregate `monthly_rev` (`ROUND(SUM(line_revenue), 2)`) by `d.year_month`.\n"
                    "3. Compute `running_ytd_rev` (cumulative sum ordered by `year_month`, rounded to 2 decimals) and "
                    "`moving_avg_3m` (3-month rolling average including current + 2 preceding rows, rounded to 2 decimals).\n"
                    "Return columns: `year_month`, `monthly_rev`, `running_ytd_rev`, `moving_avg_3m`, ordered by `year_month` ASC."
                ),
                "starter_code": "-- Output columns: year_month, monthly_rev, running_ytd_rev, moving_avg_3m\nWITH monthly AS (\n  \n)\n",
                "reference_code": (
                    "WITH monthly AS (\n"
                    "  SELECT\n"
                    "    d.year_month,\n"
                    "    SUM(oi.line_revenue) AS rev\n"
                    "  FROM fact_orders o\n"
                    "  JOIN fact_order_items oi ON o.order_id = oi.order_id\n"
                    "  JOIN dim_date d ON o.order_date = d.full_date\n"
                    "  WHERE o.status = 'Completed' AND d.year = 2024\n"
                    "  GROUP BY d.year_month\n"
                    ")\n"
                    "SELECT\n"
                    "  year_month,\n"
                    "  ROUND(rev, 2) AS monthly_rev,\n"
                    "  ROUND(SUM(rev) OVER (ORDER BY year_month ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW), 2) AS running_ytd_rev,\n"
                    "  ROUND(AVG(rev) OVER (ORDER BY year_month ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 2) AS moving_avg_3m\n"
                    "FROM monthly\n"
                    "ORDER BY year_month ASC;"
                ),
                "order_sensitive": True,
                "required_patterns": [(r"ROWS\s+BETWEEN", "Explicitly specify ROWS BETWEEN window frames.")],
                "hints": [
                    "Aggregate monthly revenue in a CTE by d.year_month first, then apply window frames in the outer query.",
                    "Use ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW for running total and ROWS BETWEEN 2 PRECEDING AND CURRENT ROW for 3-month moving average.",
                    (
                        "WITH monthly AS (\n"
                        "  SELECT d.year_month, SUM(oi.line_revenue) AS rev\n"
                        "  FROM fact_orders o\n"
                        "  JOIN fact_order_items oi ON o.order_id = oi.order_id\n"
                        "  JOIN dim_date d ON o.order_date = d.full_date\n"
                        "  WHERE o.status = 'Completed' AND d.year = 2024\n"
                        "  GROUP BY d.year_month\n"
                        ")\n"
                        "SELECT year_month, ROUND(rev, 2) AS monthly_rev,\n"
                        "  ROUND(SUM(rev) OVER (ORDER BY year_month ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW), 2) AS running_ytd_rev,\n"
                        "  ROUND(AVG(rev) OVER (ORDER BY year_month ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 2) AS moving_avg_3m\n"
                        "FROM monthly ORDER BY year_month ASC;"
                    ),
                ],
                "explanation": "Always specify ROWS BETWEEN rather than relying on the default RANGE BETWEEN, which treats ties differently.",
            },
            {
                "id": "d2_c3_lag_mom",
                "day": 2,
                "order": 3,
                "tool": "sql",
                "category": "core",
                "difficulty": "Intermediate",
                "title": "LAG() Analysis: Month-over-Month Growth %",
                "estimated_mins": 18,
                "business_scenario": "Growth analytics needs month-over-month percentage change in Completed revenue across 2025.",
                "instructions": (
                    "1. Compute monthly Completed revenue for `d.year = 2025` grouped by `d.year_month`.\n"
                    "2. Use `LAG(rev) OVER (ORDER BY year_month)` for `prev_month_rev`.\n"
                    "3. Compute `mom_growth_pct` as `ROUND((rev - prev_rev) / NULLIF(prev_rev, 0) * 100, 2)`.\n"
                    "Return columns: `year_month`, `revenue`, `prev_month_rev`, `mom_growth_pct` (rounded to 2 decimals; NULL for Jan 2025), ordered by `year_month` ASC."
                ),
                "starter_code": "-- Output columns: year_month, revenue, prev_month_rev, mom_growth_pct\n",
                "reference_code": (
                    "WITH m AS (\n"
                    "  SELECT d.year_month, SUM(oi.line_revenue) AS rev\n"
                    "  FROM fact_orders o\n"
                    "  JOIN fact_order_items oi ON o.order_id = oi.order_id\n"
                    "  JOIN dim_date d ON o.order_date = d.full_date\n"
                    "  WHERE o.status = 'Completed' AND d.year = 2025\n"
                    "  GROUP BY d.year_month\n"
                    "), lagged AS (\n"
                    "  SELECT year_month, rev, LAG(rev) OVER (ORDER BY year_month) AS prev_rev\n"
                    "  FROM m\n"
                    ")\n"
                    "SELECT\n"
                    "  year_month,\n"
                    "  ROUND(rev, 2) AS revenue,\n"
                    "  ROUND(prev_rev, 2) AS prev_month_rev,\n"
                    "  ROUND((rev - prev_rev) / NULLIF(prev_rev, 0) * 100, 2) AS mom_growth_pct\n"
                    "FROM lagged\n"
                    "ORDER BY year_month ASC;"
                ),
                "order_sensitive": True,
                "required_patterns": [(r"LAG\s*\(", "Use LAG() window function.")],
                "hints": [
                    "Wrap the monthly aggregation and LAG(rev) OVER (ORDER BY year_month) in CTEs so you don't repeat LAG(...) twice in the growth formula.",
                    "Always wrap the denominator in NULLIF(prev_rev, 0) to guard against divide-by-zero errors.",
                    (
                        "WITH m AS (\n"
                        "  SELECT d.year_month, SUM(oi.line_revenue) AS rev\n"
                        "  FROM fact_orders o JOIN fact_order_items oi ON o.order_id = oi.order_id\n"
                        "  JOIN dim_date d ON o.order_date = d.full_date\n"
                        "  WHERE o.status = 'Completed' AND d.year = 2025 GROUP BY d.year_month\n"
                        "), lagged AS (\n"
                        "  SELECT year_month, rev, LAG(rev) OVER (ORDER BY year_month) AS prev_rev FROM m\n"
                        ")\n"
                        "SELECT year_month, ROUND(rev, 2) AS revenue, ROUND(prev_rev, 2) AS prev_month_rev,\n"
                        "       ROUND((rev - prev_rev) / NULLIF(prev_rev, 0) * 100, 2) AS mom_growth_pct\n"
                        "FROM lagged ORDER BY year_month ASC;"
                    ),
                ],
                "explanation": "Stacking a second CTE for LAG() keeps the final MoM % formula readable and safe with NULLIF.",
            },
            {
                "id": "d2_c4_antijoin",
                "day": 2,
                "order": 4,
                "tool": "sql",
                "category": "core",
                "difficulty": "Advanced",
                "title": "Anti-Join Churn: Active in 2023–2024, Silent in 2025",
                "estimated_mins": 20,
                "business_scenario": "CRM wants a win-back list of customers who placed at least 1 Completed order in 2023–2024, but ZERO orders (of any status) in 2025.",
                "instructions": (
                    "Find all `dim_customers` who:\n"
                    "- Have at least 1 `Completed` order with `order_date < '2025-01-01'`\n"
                    "- Have ZERO orders in `fact_orders` with `order_date >= '2025-01-01'`\n"
                    "Return columns: `customer_id`, `customer_name`, `region`, `segment`, `last_order_date` (MAX `order_date` before 2025).\n"
                    "Order by `customer_id` ASC."
                ),
                "starter_code": "-- Output columns: customer_id, customer_name, region, segment, last_order_date\n",
                "reference_code": (
                    "WITH pre2025 AS (\n"
                    "  SELECT customer_id, MAX(order_date) AS last_order_date\n"
                    "  FROM fact_orders\n"
                    "  WHERE status = 'Completed' AND order_date < DATE '2025-01-01'\n"
                    "  GROUP BY customer_id\n"
                    ")\n"
                    "SELECT\n"
                    "  c.customer_id,\n"
                    "  c.customer_name,\n"
                    "  c.region,\n"
                    "  c.segment,\n"
                    "  p.last_order_date\n"
                    "FROM dim_customers c\n"
                    "JOIN pre2025 p ON c.customer_id = p.customer_id\n"
                    "LEFT JOIN fact_orders o25\n"
                    "  ON c.customer_id = o25.customer_id AND o25.order_date >= DATE '2025-01-01'\n"
                    "WHERE o25.order_id IS NULL\n"
                    "ORDER BY c.customer_id ASC;"
                ),
                "order_sensitive": True,
                "hints": [
                    "Build a CTE of customers with Completed orders before 2025-01-01 (and their MAX(order_date)).",
                    "LEFT JOIN fact_orders o25 ON c.customer_id = o25.customer_id AND o25.order_date >= DATE '2025-01-01' WHERE o25.order_id IS NULL (or use NOT EXISTS).",
                    (
                        "WITH pre2025 AS (\n"
                        "  SELECT customer_id, MAX(order_date) AS last_order_date\n"
                        "  FROM fact_orders WHERE status = 'Completed' AND order_date < DATE '2025-01-01' GROUP BY customer_id\n"
                        ")\n"
                        "SELECT c.customer_id, c.customer_name, c.region, c.segment, p.last_order_date\n"
                        "FROM dim_customers c\n"
                        "JOIN pre2025 p ON c.customer_id = p.customer_id\n"
                        "LEFT JOIN fact_orders o25 ON c.customer_id = o25.customer_id AND o25.order_date >= DATE '2025-01-01'\n"
                        "WHERE o25.order_id IS NULL ORDER BY c.customer_id ASC;"
                    ),
                ],
                "explanation": "Putting the 2025 condition in the LEFT JOIN ON clause keeps non-matching customers so WHERE o25.order_id IS NULL catches churned accounts.",
            },
            {
                "id": "d2_c5_dedup_clean",
                "day": 2,
                "order": 5,
                "tool": "sql",
                "category": "core",
                "difficulty": "Advanced",
                "title": "ETL in SQL: Deduplicate & Clean raw_orders_messy",
                "estimated_mins": 22,
                "business_scenario": "Staging table `raw_orders_messy` has duplicate `order_id`s, messy whitespace/casing, `$1,234.50` strings, NULL discounts, and negative quantity anomalies.",
                "instructions": (
                    "Clean `raw_orders_messy` and aggregate by clean region:\n"
                    "1. Deduplicate by `order_id`, keeping ONLY the latest row by `updated_at DESC` (tie-break `raw_id DESC`).\n"
                    "2. Remove invalid rows where `quantity <= 0`.\n"
                    "3. Normalize `region` with `UPPER(TRIM(region))` and `status` with `UPPER(TRIM(status))`.\n"
                    "4. Keep only `UPPER(TRIM(status)) = 'COMPLETED'`.\n"
                    "5. Parse `gross_amount` by removing `$` and `,` and casting to `DOUBLE`.\n"
                    "Return columns: `clean_region`, `valid_orders` (COUNT), and `total_gross` (`ROUND(SUM(clean_amount), 2)`), ordered by `total_gross` DESC."
                ),
                "starter_code": "-- Output columns: clean_region, valid_orders, total_gross\n",
                "reference_code": (
                    "WITH dedup AS (\n"
                    "  SELECT\n"
                    "    *,\n"
                    "    ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY updated_at DESC, raw_id DESC) AS rn\n"
                    "  FROM raw_orders_messy\n"
                    ")\n"
                    "SELECT\n"
                    "  UPPER(TRIM(region)) AS clean_region,\n"
                    "  COUNT(*) AS valid_orders,\n"
                    "  ROUND(SUM(CAST(REPLACE(REPLACE(gross_amount, '$', ''), ',', '') AS DOUBLE)), 2) AS total_gross\n"
                    "FROM dedup\n"
                    "WHERE rn = 1\n"
                    "  AND quantity > 0\n"
                    "  AND UPPER(TRIM(status)) = 'COMPLETED'\n"
                    "GROUP BY UPPER(TRIM(region))\n"
                    "ORDER BY total_gross DESC;"
                ),
                "order_sensitive": True,
                "required_patterns": [(r"ROW_NUMBER\s*\(", "Use ROW_NUMBER() OVER (PARTITION BY order_id ...) to deduplicate.")],
                "hints": [
                    "Deduplicate BEFORE filtering status/quantity so an older invalid duplicate doesn't sneak in if the newest row changed status!",
                    "Use REPLACE(REPLACE(gross_amount, '$', ''), ',', '') inside CAST(... AS DOUBLE).",
                    (
                        "WITH dedup AS (\n"
                        "  SELECT *, ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY updated_at DESC, raw_id DESC) AS rn\n"
                        "  FROM raw_orders_messy\n"
                        ")\n"
                        "SELECT UPPER(TRIM(region)) AS clean_region, COUNT(*) AS valid_orders,\n"
                        "       ROUND(SUM(CAST(REPLACE(REPLACE(gross_amount, '$', ''), ',', '') AS DOUBLE)), 2) AS total_gross\n"
                        "FROM dedup\n"
                        "WHERE rn = 1 AND quantity > 0 AND UPPER(TRIM(status)) = 'COMPLETED'\n"
                        "GROUP BY UPPER(TRIM(region)) ORDER BY total_gross DESC;"
                    ),
                ],
                "explanation": "Deduplicating via ROW_NUMBER() first ensures we inspect only the authoritative latest state of each order before applying business filters.",
            },
            {
                "id": "d2_c6_debug_fanout",
                "day": 2,
                "order": 6,
                "tool": "sql",
                "category": "debug",
                "difficulty": "Advanced",
                "title": "Debug Broken SQL: Fix the Join Fan-Out Bug",
                "estimated_mins": 18,
                "business_scenario": "A junior analyst wrote the starter query below to report 2024 Completed `item_revenue` and `shipping_total` by `region`—but `shipping_total` is inflated ~2.1x due to join fan-out!",
                "instructions": (
                    "Fix the buggy query in the editor so that:\n"
                    "- Each order's `shipping_cost` is counted ONCE per order (never multiplied by the number of items in `fact_order_items`!).\n"
                    "- Filter strictly to `status = 'Completed'` and `EXTRACT(YEAR FROM order_date) = 2024`.\n"
                    "Return columns: `region`, `order_count` (distinct orders), `item_revenue` (`ROUND(..., 2)`), `shipping_total` (`ROUND(..., 2)`).\n"
                    "Order by `item_revenue` DESC."
                ),
                "starter_code": (
                    "-- BUGGY QUERY: Fix the shipping_total fan-out!\n"
                    "SELECT\n"
                    "  c.region,\n"
                    "  COUNT(DISTINCT o.order_id) AS order_count,\n"
                    "  ROUND(SUM(oi.line_revenue), 2) AS item_revenue,\n"
                    "  ROUND(SUM(o.shipping_cost), 2) AS shipping_total\n"
                    "FROM fact_orders o\n"
                    "JOIN fact_order_items oi ON o.order_id = oi.order_id\n"
                    "JOIN dim_customers c ON o.customer_id = c.customer_id\n"
                    "WHERE o.status = 'Completed'\n"
                    "  AND EXTRACT(YEAR FROM o.order_date) = 2024\n"
                    "GROUP BY c.region\n"
                    "ORDER BY item_revenue DESC;"
                ),
                "reference_code": (
                    "WITH order_items_agg AS (\n"
                    "  SELECT order_id, SUM(line_revenue) AS order_rev\n"
                    "  FROM fact_order_items\n"
                    "  GROUP BY order_id\n"
                    ")\n"
                    "SELECT\n"
                    "  c.region,\n"
                    "  COUNT(o.order_id) AS order_count,\n"
                    "  ROUND(SUM(oia.order_rev), 2) AS item_revenue,\n"
                    "  ROUND(SUM(o.shipping_cost), 2) AS shipping_total\n"
                    "FROM fact_orders o\n"
                    "JOIN order_items_agg oia ON o.order_id = oia.order_id\n"
                    "JOIN dim_customers c ON o.customer_id = c.customer_id\n"
                    "WHERE o.status = 'Completed'\n"
                    "  AND EXTRACT(YEAR FROM o.order_date) = 2024\n"
                    "GROUP BY c.region\n"
                    "ORDER BY item_revenue DESC;"
                ),
                "order_sensitive": True,
                "hints": [
                    "fact_orders has 1 row per order; fact_order_items has multiple rows per order. Joining them expands each order row!",
                    "Pre-aggregate fact_order_items to order_id grain inside a CTE first, THEN join to fact_orders.",
                    (
                        "WITH order_items_agg AS (\n"
                        "  SELECT order_id, SUM(line_revenue) AS order_rev FROM fact_order_items GROUP BY order_id\n"
                        ")\n"
                        "SELECT c.region, COUNT(o.order_id) AS order_count,\n"
                        "       ROUND(SUM(oia.order_rev), 2) AS item_revenue,\n"
                        "       ROUND(SUM(o.shipping_cost), 2) AS shipping_total\n"
                        "FROM fact_orders o\n"
                        "JOIN order_items_agg oia ON o.order_id = oia.order_id\n"
                        "JOIN dim_customers c ON o.customer_id = c.customer_id\n"
                        "WHERE o.status = 'Completed' AND EXTRACT(YEAR FROM o.order_date) = 2024\n"
                        "GROUP BY c.region ORDER BY item_revenue DESC;"
                    ),
                ],
                "explanation": "Pre-aggregating the child table (fact_order_items) to the parent grain (order_id) before joining eliminates 1-to-many fan-out completely.",
            },
        ],
        "test": {
            "id": "day2_test",
            "title": "Day 2 SQL Mastery Test",
            "duration_mins": 20,
            "pass_pct": 75,
            "description": "Closed-book 20-minute SQL assessment covering CTEs, Window Functions, and Anti-Joins.",
            "questions": [
                {
                    "id": "d2_t_q1",
                    "tool": "sql",
                    "title": "Window Rank: Top Customer per Region in 2025",
                    "prompt": (
                        "Find the #1 highest-spending customer (`status = 'Completed'`, year `2025`) in each `region`.\n"
                        "Return columns: `region`, `customer_name`, `total_spend` (`ROUND(SUM(line_revenue), 2)`), ordered by `region` ASC."
                    ),
                    "starter_code": "WITH cust_spend AS (\n  \n)\n",
                    "reference_code": (
                        "WITH cust_spend AS (\n"
                        "  SELECT\n"
                        "    c.region,\n"
                        "    c.customer_name,\n"
                        "    ROUND(SUM(oi.line_revenue), 2) AS total_spend,\n"
                        "    ROW_NUMBER() OVER (PARTITION BY c.region ORDER BY SUM(oi.line_revenue) DESC, c.customer_id ASC) AS rn\n"
                        "  FROM fact_orders o\n"
                        "  JOIN fact_order_items oi ON o.order_id = oi.order_id\n"
                        "  JOIN dim_customers c ON o.customer_id = c.customer_id\n"
                        "  WHERE o.status = 'Completed' AND EXTRACT(YEAR FROM o.order_date) = 2025\n"
                        "  GROUP BY c.region, c.customer_id, c.customer_name\n"
                        ")\n"
                        "SELECT region, customer_name, total_spend\n"
                        "FROM cust_spend WHERE rn = 1 ORDER BY region ASC;"
                    ),
                    "order_sensitive": True,
                },
                {
                    "id": "d2_t_q2",
                    "tool": "sql",
                    "title": "Anti-Join: Never-Ordered Customers by Segment",
                    "prompt": (
                        "Count how many customers in `dim_customers` have ZERO rows in `fact_orders` (all-time), grouped by `segment`.\n"
                        "Return columns: `segment`, `zero_order_customers`, ordered by `zero_order_customers` DESC."
                    ),
                    "starter_code": "SELECT\n",
                    "reference_code": (
                        "SELECT\n"
                        "  c.segment,\n"
                        "  COUNT(c.customer_id) AS zero_order_customers\n"
                        "FROM dim_customers c\n"
                        "LEFT JOIN fact_orders o ON c.customer_id = o.customer_id\n"
                        "WHERE o.order_id IS NULL\n"
                        "GROUP BY c.segment\n"
                        "ORDER BY zero_order_customers DESC;"
                    ),
                    "order_sensitive": True,
                },
                {
                    "id": "d2_t_q3",
                    "tool": "sql",
                    "title": "YoY Quarterly Revenue Comparison with LAG",
                    "prompt": (
                        "For `quarter = 4` (Q4) across 2023, 2024, and 2025 (`status = 'Completed'`), compute `year`, `q4_revenue` (`ROUND(SUM(line_revenue), 2)`), "
                        "and `prev_year_q4_rev` using `LAG()`. Order by `year` ASC."
                    ),
                    "starter_code": "WITH q4 AS (\n  \n)\n",
                    "reference_code": (
                        "WITH q4 AS (\n"
                        "  SELECT d.year, ROUND(SUM(oi.line_revenue), 2) AS q4_revenue\n"
                        "  FROM fact_orders o\n"
                        "  JOIN fact_order_items oi ON o.order_id = oi.order_id\n"
                        "  JOIN dim_date d ON o.order_date = d.full_date\n"
                        "  WHERE o.status = 'Completed' AND d.quarter = 4\n"
                        "  GROUP BY d.year\n"
                        ")\n"
                        "SELECT year, q4_revenue, LAG(q4_revenue) OVER (ORDER BY year) AS prev_year_q4_rev\n"
                        "FROM q4 ORDER BY year ASC;"
                    ),
                    "order_sensitive": True,
                },
            ],
        },
    }
