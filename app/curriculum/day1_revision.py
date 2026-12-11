"""Day 1: Quick Revision & Skill Diagnostic across SQL, Python, Excel, and DAX."""

from __future__ import annotations

from app.curriculum.grid_helpers import build_orders_agg_grid, build_xlookup_grid


def get_day1() -> dict:
    return {
        "day": 1,
        "title": "Quick Revision & Diagnostic",
        "subtitle": "Warm up across SQL, Python, Excel & DAX and diagnose gaps before deep dives",
        "estimated_hours": "2.0–2.5 hrs",
        "focus_tools": ["sql", "python", "excel", "dax"],
        "revision_brief": {
            "overview": (
                "Day 1 gives you a rapid-fire refresher across all four analytics tools on the NovaCart "
                "E-Commerce Star Schema. The goal is to recall core syntax from memory—without AI—"
                "and spot which tool feels rustiest."
            ),
            "key_concepts": [
                "SQL: Logical execution order (FROM -> WHERE -> GROUP BY -> HAVING -> SELECT -> ORDER BY).",
                "Python (Pandas): Chaining .merge(), .query() / boolean masks, and .groupby().agg() without loops.",
                "Excel: Locking range references with $ ($A$2:$A$19) so formulas don't break when copied down.",
                "DAX: Filter Context vs Row Context — CALCULATE() modifies filter context; SUMX() iterates rows.",
            ],
            "common_traps": [
                "Forgetting to filter fact_orders[status] = 'Completed' when calculating net business revenue.",
                "In SQL, putting an aggregate condition in WHERE instead of HAVING.",
                "In Excel, forgetting $ on lookup/criteria ranges before dragging a formula down.",
                "In DAX, writing SUM(table[a] * table[b]) instead of SUMX(table, table[a] * table[b]).",
            ],
        },
        "challenges": [
            {
                "id": "d1_c1_sql_rev",
                "day": 1,
                "order": 1,
                "tool": "sql",
                "category": "revision",
                "difficulty": "Refresher",
                "title": "SQL Refresher: Completed Revenue by Region & Channel",
                "estimated_mins": 12,
                "business_scenario": "Leadership wants a clean breakdown of Completed order revenue across customer regions and order channels for 2024.",
                "instructions": (
                    "Write a SQL query joining `fact_orders`, `fact_order_items`, and `dim_customers`.\n"
                    "Filter to `status = 'Completed'` and orders in year `2024`.\n"
                    "Return columns: `region`, `channel`, `order_count` (distinct `order_id`), and `total_revenue` (`ROUND(SUM(line_revenue), 2)`).\n"
                    "Keep only groups with `total_revenue >= 15000`, and sort by `total_revenue` DESC."
                ),
                "starter_code": (
                    "-- Output columns: region, channel, order_count, total_revenue\n"
                    "SELECT\n"
                    "  -- your query here\n"
                ),
                "reference_code": (
                    "SELECT\n"
                    "  c.region,\n"
                    "  o.channel,\n"
                    "  COUNT(DISTINCT o.order_id) AS order_count,\n"
                    "  ROUND(SUM(oi.line_revenue), 2) AS total_revenue\n"
                    "FROM fact_orders o\n"
                    "JOIN fact_order_items oi ON o.order_id = oi.order_id\n"
                    "JOIN dim_customers c ON o.customer_id = c.customer_id\n"
                    "WHERE o.status = 'Completed'\n"
                    "  AND EXTRACT(YEAR FROM o.order_date) = 2024\n"
                    "GROUP BY c.region, o.channel\n"
                    "HAVING SUM(oi.line_revenue) >= 15000\n"
                    "ORDER BY total_revenue DESC;"
                ),
                "order_sensitive": True,
                "hints": [
                    "Join fact_orders -> fact_order_items on order_id and -> dim_customers on customer_id. Filter year with EXTRACT(YEAR FROM o.order_date) = 2024.",
                    "Use COUNT(DISTINCT o.order_id) so multiple items per order aren't double-counted as separate orders, and HAVING SUM(oi.line_revenue) >= 15000 after GROUP BY.",
                    (
                        "SELECT c.region, o.channel, COUNT(DISTINCT o.order_id) AS order_count, ROUND(SUM(oi.line_revenue), 2) AS total_revenue\n"
                        "FROM fact_orders o\n"
                        "JOIN fact_order_items oi ON o.order_id = oi.order_id\n"
                        "JOIN dim_customers c ON o.customer_id = c.customer_id\n"
                        "WHERE o.status = 'Completed' AND EXTRACT(YEAR FROM o.order_date) = 2024\n"
                        "GROUP BY c.region, o.channel\n"
                        "HAVING SUM(oi.line_revenue) >= 15000\n"
                        "ORDER BY total_revenue DESC;"
                    ),
                ],
                "explanation": "COUNT(DISTINCT o.order_id) prevents line-item grain inflation, and HAVING filters groups post-aggregation.",
            },
            {
                "id": "d1_c2_sql_cte",
                "day": 1,
                "order": 2,
                "tool": "sql",
                "category": "revision",
                "difficulty": "Intermediate",
                "title": "SQL Quick Check: Top Category by Margin %",
                "estimated_mins": 12,
                "business_scenario": "Which product categories deliver the highest gross margin percentage on Completed orders across all years?",
                "instructions": (
                    "Using `fact_orders`, `fact_order_items`, and `dim_products`, compute Completed order metrics by `category`:\n"
                    "Return columns: `category`, `revenue` (`ROUND(SUM(line_revenue), 2)`), `cost` (`ROUND(SUM(line_cost), 2)`), "
                    "and `margin_pct` (`ROUND((SUM(line_revenue) - SUM(line_cost)) / SUM(line_revenue) * 100, 2)`).\n"
                    "Order by `margin_pct` DESC."
                ),
                "starter_code": "-- Output columns: category, revenue, cost, margin_pct\nSELECT\n",
                "reference_code": (
                    "WITH cat_totals AS (\n"
                    "  SELECT\n"
                    "    p.category,\n"
                    "    SUM(oi.line_revenue) AS rev,\n"
                    "    SUM(oi.line_cost) AS cost\n"
                    "  FROM fact_order_items oi\n"
                    "  JOIN fact_orders o ON oi.order_id = o.order_id\n"
                    "  JOIN dim_products p ON oi.product_id = p.product_id\n"
                    "  WHERE o.status = 'Completed'\n"
                    "  GROUP BY p.category\n"
                    ")\n"
                    "SELECT\n"
                    "  category,\n"
                    "  ROUND(rev, 2) AS revenue,\n"
                    "  ROUND(cost, 2) AS cost,\n"
                    "  ROUND((rev - cost) / rev * 100, 2) AS margin_pct\n"
                    "FROM cat_totals\n"
                    "ORDER BY margin_pct DESC;"
                ),
                "order_sensitive": True,
                "hints": [
                    "Aggregate SUM(line_revenue) and SUM(line_cost) per category in a CTE first, then calculate margin_pct in the outer SELECT.",
                    "In the outer SELECT: ROUND((rev - cost) / rev * 100, 2) AS margin_pct ORDER BY margin_pct DESC.",
                    (
                        "WITH cat_totals AS (\n"
                        "  SELECT p.category, SUM(oi.line_revenue) AS rev, SUM(oi.line_cost) AS cost\n"
                        "  FROM fact_order_items oi\n"
                        "  JOIN fact_orders o ON oi.order_id = o.order_id\n"
                        "  JOIN dim_products p ON oi.product_id = p.product_id\n"
                        "  WHERE o.status = 'Completed'\n"
                        "  GROUP BY p.category\n"
                        ")\n"
                        "SELECT category, ROUND(rev, 2) AS revenue, ROUND(cost, 2) AS cost,\n"
                        "       ROUND((rev - cost) / rev * 100, 2) AS margin_pct\n"
                        "FROM cat_totals ORDER BY margin_pct DESC;"
                    ),
                ],
                "explanation": "A CTE avoids repeating SUM(...) expressions multiple times and makes ratio calculations clean and readable.",
            },
            {
                "id": "d1_c3_py_rev",
                "day": 1,
                "order": 3,
                "tool": "python",
                "category": "revision",
                "difficulty": "Refresher",
                "title": "Python Refresher: Merge, Filter & Named Aggregation",
                "estimated_mins": 12,
                "business_scenario": "Compute segment-level Completed order revenue and average order item revenue in Pandas.",
                "instructions": (
                    "Available DataFrames: `orders`, `order_items`, `customers`.\n"
                    "1. Merge `order_items` with `orders` (`order_id`) and `customers` (`customer_id`).\n"
                    "2. Filter to `status == 'Completed'`.\n"
                    "3. Group by `segment` and compute `total_revenue` (sum of `line_revenue`, rounded to 2 decimals) and `avg_line_revenue` (mean of `line_revenue`, rounded to 2 decimals).\n"
                    "4. Reset index, sort by `total_revenue` descending, and assign the DataFrame to `result`."
                ),
                "starter_code": (
                    "# Available: orders, order_items, customers, pd, np\n"
                    "# Assign final DataFrame to `result`\n"
                    "result = None\n"
                ),
                "reference_code": (
                    "df = (\n"
                    "    order_items\n"
                    "    .merge(orders[orders['status'] == 'Completed'][['order_id', 'customer_id']], on='order_id')\n"
                    "    .merge(customers[['customer_id', 'segment']], on='customer_id')\n"
                    ")\n"
                    "result = (\n"
                    "    df.groupby('segment', as_index=False)\n"
                    "      .agg(total_revenue=('line_revenue', 'sum'), avg_line_revenue=('line_revenue', 'mean'))\n"
                    "      .assign(\n"
                    "          total_revenue=lambda d: d['total_revenue'].round(2),\n"
                    "          avg_line_revenue=lambda d: d['avg_line_revenue'].round(2),\n"
                    "      )\n"
                    "      .sort_values('total_revenue', ascending=False)\n"
                    ")"
                ),
                "order_sensitive": True,
                "hints": [
                    "Filter `orders` to status == 'Completed' before merging to keep the merged DataFrame lean.",
                    "Use df.groupby('segment', as_index=False).agg(total_revenue=('line_revenue', 'sum'), avg_line_revenue=('line_revenue', 'mean')).",
                    (
                        "df = order_items.merge(orders[orders['status'] == 'Completed'][['order_id', 'customer_id']], on='order_id').merge(customers[['customer_id', 'segment']], on='customer_id')\n"
                        "result = df.groupby('segment', as_index=False).agg(total_revenue=('line_revenue', 'sum'), avg_line_revenue=('line_revenue', 'mean'))\n"
                        "result['total_revenue'] = result['total_revenue'].round(2)\n"
                        "result['avg_line_revenue'] = result['avg_line_revenue'].round(2)\n"
                        "result = result.sort_values('total_revenue', ascending=False)"
                    ),
                ],
                "explanation": "Named aggregation in .groupby().agg(col=(src, func)) produces clean flat columns without MultiIndex headaches.",
            },
            {
                "id": "d1_c4_py_clean",
                "day": 1,
                "order": 4,
                "tool": "python",
                "category": "revision",
                "difficulty": "Intermediate",
                "title": "Python Quick Check: Vectorized Discount Flag & Net Check",
                "estimated_mins": 10,
                "business_scenario": "Audit `order_items` on Completed orders: classify each line item as 'Discounted' vs 'Full Price' and compute total revenue by tier.",
                "instructions": (
                    "Merge `order_items` with `orders[['order_id', 'status']]` and keep `status == 'Completed'`.\n"
                    "Create column `price_tier` using `np.where(discount_pct > 0, 'Discounted', 'Full Price')`.\n"
                    "Group by `price_tier` and compute `item_count` (count of `order_item_id`) and `revenue` (sum of `line_revenue`, rounded to 2 decimals).\n"
                    "Return a DataFrame with columns `['price_tier', 'item_count', 'revenue']` sorted by `revenue` descending in `result`."
                ),
                "starter_code": "# Assign final DataFrame to `result`\n",
                "reference_code": (
                    "df = order_items.merge(orders[orders['status'] == 'Completed'][['order_id']], on='order_id')\n"
                    "df['price_tier'] = np.where(df['discount_pct'] > 0, 'Discounted', 'Full Price')\n"
                    "result = (\n"
                    "    df.groupby('price_tier', as_index=False)\n"
                    "      .agg(item_count=('order_item_id', 'count'), revenue=('line_revenue', 'sum'))\n"
                    "      .assign(revenue=lambda d: d['revenue'].round(2))\n"
                    "      .sort_values('revenue', ascending=False)\n"
                    ")"
                ),
                "order_sensitive": True,
                "hints": [
                    "np.where(condition, 'Discounted', 'Full Price') operates over the whole column in C speed.",
                    "Group by 'price_tier' with .agg(item_count=('order_item_id', 'count'), revenue=('line_revenue', 'sum')).",
                    (
                        "df = order_items.merge(orders[orders['status'] == 'Completed'][['order_id']], on='order_id')\n"
                        "df['price_tier'] = np.where(df['discount_pct'] > 0, 'Discounted', 'Full Price')\n"
                        "result = df.groupby('price_tier', as_index=False).agg(item_count=('order_item_id', 'count'), revenue=('line_revenue', 'sum'))\n"
                        "result['revenue'] = result['revenue'].round(2)\n"
                        "result = result.sort_values('revenue', ascending=False)"
                    ),
                ],
                "explanation": "np.where replaces slow row-by-row .apply(lambda ...) calls with vectorized NumPy array indexing.",
            },
            {
                "id": "d1_c5_xls_rev",
                "day": 1,
                "order": 5,
                "tool": "excel",
                "category": "revision",
                "difficulty": "Refresher",
                "title": "Excel Refresher: Locked SUMIFS Summary",
                "estimated_mins": 10,
                "business_scenario": "Calculate the total `line_revenue` for Completed Electronics orders in the West region from the sample grid.",
                "instructions": (
                    "In cell `J2`, write a single `SUMIFS` formula over rows `2:19`:\n"
                    "- Sum range: `F2:F19` (`line_revenue`)\n"
                    "- Criteria 1: `B2:B19` equals `\"Completed\"`\n"
                    "- Criteria 2: `C2:C19` equals `\"West\"`\n"
                    "- Criteria 3: `D2:D19` equals `\"Electronics\"`"
                ),
                "starter_code": "=SUMIFS(",
                "reference_code": '=SUMIFS($F$2:$F$19, $B$2:$B$19, "Completed", $C$2:$C$19, "West", $D$2:$D$19, "Electronics")',
                "excel_spec": {
                    "sheets": build_orders_agg_grid(),
                    "active_sheet": "Sheet1",
                    "mode": "cells",
                    "anchor_cell": "J2",
                    "target_cells": ["J2"],
                    "required_functions": ["SUMIFS"],
                },
                "hints": [
                    "SUMIFS syntax: =SUMIFS(sum_range, criteria_range1, criteria1, criteria_range2, criteria2, ...).",
                    '=SUMIFS($F$2:$F$19, $B$2:$B$19, "Completed", ...)',
                    '=SUMIFS($F$2:$F$19, $B$2:$B$19, "Completed", $C$2:$C$19, "West", $D$2:$D$19, "Electronics")',
                ],
                "explanation": "SUMIFS puts the sum_range FIRST (unlike SUMIF where sum_range comes last) and accepts multiple range/criteria pairs.",
            },
            {
                "id": "d1_c6_dax_rev",
                "day": 1,
                "order": 6,
                "tool": "dax",
                "category": "revision",
                "difficulty": "Refresher",
                "title": "DAX Refresher: Completed Gross Margin",
                "estimated_mins": 12,
                "business_scenario": "Compute total Gross Margin (`line_revenue - line_cost`) strictly for Completed orders across any visual grouping.",
                "instructions": (
                    "Write a DAX measure that sums `(fact_order_items[line_revenue] - fact_order_items[line_cost])` "
                    "only where `fact_orders[status] = \"Completed\"`.\n"
                    "Test your measure across Categories and verify the Grand Total updates dynamically when you toggle slicers."
                ),
                "starter_code": "Completed Margin =\n",
                "reference_code": (
                    'Completed Margin =\n'
                    'CALCULATE(\n'
                    '  SUMX(fact_order_items, fact_order_items[line_revenue] - fact_order_items[line_cost]),\n'
                    '  fact_orders[status] = "Completed"\n'
                    ')'
                ),
                "dax_spec": {
                    "primary_group_by": "category",
                    "primary_slicers": {},
                    "test_contexts": [
                        {"group_by": "category", "slicers": {"year": [2024]}, "label": "Year = 2024"},
                        {"group_by": "region", "slicers": {"segment": ["Enterprise"]}, "label": "Region x Enterprise"},
                    ],
                    "required_patterns": [(r"CALCULATE", "Use CALCULATE to apply the Completed status filter.")],
                },
                "hints": [
                    "Wrap a row-level calculation (or SUM difference) inside CALCULATE(..., fact_orders[status] = \"Completed\").",
                    'CALCULATE(SUMX(fact_order_items, fact_order_items[line_revenue] - fact_order_items[line_cost]), fact_orders[status] = "Completed")',
                    'Completed Margin =\nCALCULATE(\n  SUMX(fact_order_items, fact_order_items[line_revenue] - fact_order_items[line_cost]),\n  fact_orders[status] = "Completed"\n)',
                ],
                "explanation": "CALCULATE modifies filter context before evaluating SUMX; the 1->* relationship from fact_orders automatically filters fact_order_items.",
            },
        ],
        "test": {
            "id": "day1_test",
            "title": "Day 1 Baseline Diagnostic Test",
            "duration_mins": 15,
            "pass_pct": 75,
            "description": "Closed-book check across all 4 tools. Hints and Cheat Sheet are locked during the test.",
            "questions": [
                {
                    "id": "d1_t_q1",
                    "tool": "sql",
                    "title": "SQL: Returned Order Count & Refund Total by Reason",
                    "prompt": (
                        "Query `fact_returns` to return `reason`, `return_count` (COUNT of `return_id`), "
                        "and `total_refund` (`ROUND(SUM(refund_amount), 2)`), ordered by `total_refund` DESC."
                    ),
                    "starter_code": "SELECT\n",
                    "reference_code": (
                        "SELECT\n"
                        "  reason,\n"
                        "  COUNT(return_id) AS return_count,\n"
                        "  ROUND(SUM(refund_amount), 2) AS total_refund\n"
                        "FROM fact_returns\n"
                        "GROUP BY reason\n"
                        "ORDER BY total_refund DESC;"
                    ),
                    "order_sensitive": True,
                },
                {
                    "id": "d1_t_q2",
                    "tool": "python",
                    "title": "Python: 2025 Completed Order Count by Channel",
                    "prompt": (
                        "Using `orders`, filter to `status == 'Completed'` and `order_date` starting with `'2025'`. "
                        "Group by `channel` (`as_index=False`) with `order_count` = count of `order_id`, sorted by `order_count` descending. Assign to `result`."
                    ),
                    "starter_code": "# Assign DataFrame to `result`\n",
                    "reference_code": (
                        "sub = orders[(orders['status'] == 'Completed') & (orders['order_date'].str.startswith('2025'))]\n"
                        "result = sub.groupby('channel', as_index=False).agg(order_count=('order_id', 'count')).sort_values('order_count', ascending=False)"
                    ),
                    "order_sensitive": True,
                },
                {
                    "id": "d1_t_q3",
                    "tool": "excel",
                    "title": "Excel: XLOOKUP Unit Cost",
                    "prompt": (
                        "In cell `F2` of `Sheet1` (to fill down `F2:F9`), write an `XLOOKUP` formula to look up `B2` (`product_id`) "
                        "in `Products!$A$2:$A$13` and return `unit_cost` from `Products!$D$2:$D$13`."
                    ),
                    "starter_code": "=",
                    "reference_code": "=XLOOKUP(B2, Products!$A$2:$A$13, Products!$D$2:$D$13)",
                    "excel_spec": {
                        "sheets": build_xlookup_grid(),
                        "active_sheet": "Sheet1",
                        "mode": "cells",
                        "anchor_cell": "F2",
                        "target_cells": [f"F{r}" for r in range(2, 10)],
                        "required_functions": ["XLOOKUP"],
                    },
                },
                {
                    "id": "d1_t_q4",
                    "tool": "dax",
                    "title": "DAX: Average Order Item Revenue (Completed)",
                    "prompt": (
                        "Write a DAX measure computing average `fact_order_items[line_revenue]` strictly for `fact_orders[status] = \"Completed\"`."
                    ),
                    "starter_code": "Completed Avg Line Rev =\n",
                    "reference_code": 'CALCULATE(AVERAGE(fact_order_items[line_revenue]), fact_orders[status] = "Completed")',
                    "dax_spec": {
                        "primary_group_by": "category",
                        "primary_slicers": {},
                        "test_contexts": [
                            {"group_by": "region", "slicers": {"year": [2025]}, "label": "Year = 2025 by Region"},
                        ],
                    },
                },
            ],
        },
    }
