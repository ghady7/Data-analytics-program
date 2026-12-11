"""Day 6: Cross-Tool Translation & Real-World Production Debugging."""

from __future__ import annotations

from app.curriculum.grid_helpers import build_category_summary_grid


def get_day6() -> dict:
    return {
        "day": 6,
        "title": "Cross-Tool Translation & Debugging",
        "subtitle": "Solve the exact same business problem across SQL, Python, Excel & DAX + production bug fixes",
        "estimated_hours": "2.5–3.0 hrs",
        "focus_tools": ["sql", "python", "excel", "dax"],
        "revision_brief": {
            "overview": (
                "Senior analysts don't think in isolated syntax—they translate the same business logic fluently across "
                "SQL warehouses, Python notebooks, Excel workbooks, and Power BI DAX models. Today you solve the exact "
                "same Category Revenue Share problem in all 4 tools, then debug two realistic production incidents."
            ),
            "key_concepts": [
                "SQL Share of Total: `SUM(rev) / SUM(SUM(rev)) OVER ()` (window aggregate over aggregated CTE!).",
                "Python Share of Total: `agg['share_pct'] = (agg['rev'] / agg['rev'].sum() * 100).round(2)` or `.transform('sum')`.",
                "Excel Share of Total: `=G2 / SUM($G$2:$G$6)` with absolute denominator lock.",
                "DAX Share of Total: `DIVIDE([Completed Rev], CALCULATE([Completed Rev], REMOVEFILTERS(dim_products[category])))`.",
            ],
            "common_traps": [
                "Mixing up 0–100 percentages (SQL/Python) vs 0–1 decimal shares (Excel/DAX formatted as %).",
                "Broken LEFT JOIN filters in SQL (`WHERE` vs `ON`) silently dropping zero-match rows.",
                "Integer division or naive `fillna(0)` skewing averages in Python.",
            ],
        },
        "challenges": [
            {
                "id": "d6_c1_sql_share",
                "day": 6,
                "order": 1,
                "tool": "sql",
                "category": "synthesis",
                "difficulty": "Advanced",
                "title": "4-Tool Synthesis (1/4 SQL): Category Revenue, Share % & Rank",
                "estimated_mins": 16,
                "business_scenario": "Compute 2025 Completed revenue, % share of total 2025 Completed revenue, and revenue rank by `category`.",
                "instructions": (
                    "Using `fact_orders`, `fact_order_items`, `dim_products`, and `dim_date` (`status = 'Completed'` and `year = 2025`):\n"
                    "Return columns: `category`, `revenue` (`ROUND(SUM(line_revenue), 2)`), "
                    "`share_pct` (`ROUND(SUM(line_revenue) * 100.0 / SUM(SUM(line_revenue)) OVER (), 2)`), "
                    "and `rev_rank` (`DENSE_RANK() OVER (ORDER BY SUM(line_revenue) DESC)`).\n"
                    "Order by `rev_rank` ASC."
                ),
                "starter_code": "-- Output columns: category, revenue, share_pct, rev_rank\n",
                "reference_code": (
                    "WITH cat_rev AS (\n"
                    "  SELECT p.category, SUM(oi.line_revenue) AS rev\n"
                    "  FROM fact_orders o\n"
                    "  JOIN fact_order_items oi ON o.order_id = oi.order_id\n"
                    "  JOIN dim_products p ON oi.product_id = p.product_id\n"
                    "  JOIN dim_date d ON o.order_date = d.full_date\n"
                    "  WHERE o.status = 'Completed' AND d.year = 2025\n"
                    "  GROUP BY p.category\n"
                    ")\n"
                    "SELECT\n"
                    "  category,\n"
                    "  ROUND(rev, 2) AS revenue,\n"
                    "  ROUND(rev * 100.0 / SUM(rev) OVER (), 2) AS share_pct,\n"
                    "  DENSE_RANK() OVER (ORDER BY rev DESC) AS rev_rank\n"
                    "FROM cat_rev\n"
                    "ORDER BY rev_rank ASC;"
                ),
                "order_sensitive": True,
                "hints": [
                    "Aggregate category revenue in a CTE first, then divide each row's rev by SUM(rev) OVER () in the outer SELECT.",
                    "Use DENSE_RANK() OVER (ORDER BY rev DESC) AS rev_rank.",
                    (
                        "WITH cat_rev AS (\n"
                        "  SELECT p.category, SUM(oi.line_revenue) AS rev\n"
                        "  FROM fact_orders o JOIN fact_order_items oi ON o.order_id = oi.order_id\n"
                        "  JOIN dim_products p ON oi.product_id = p.product_id JOIN dim_date d ON o.order_date = d.full_date\n"
                        "  WHERE o.status = 'Completed' AND d.year = 2025 GROUP BY p.category\n"
                        ")\n"
                        "SELECT category, ROUND(rev, 2) AS revenue, ROUND(rev * 100.0 / SUM(rev) OVER (), 2) AS share_pct,\n"
                        "       DENSE_RANK() OVER (ORDER BY rev DESC) AS rev_rank\n"
                        "FROM cat_rev ORDER BY rev_rank ASC;"
                    ),
                ],
                "explanation": "SUM(rev) OVER () computes the grand total across all aggregated categories without collapsing rows.",
            },
            {
                "id": "d6_c2_py_share",
                "day": 6,
                "order": 2,
                "tool": "python",
                "category": "synthesis",
                "difficulty": "Advanced",
                "title": "4-Tool Synthesis (2/4 Python): Category Revenue, Share % & Rank",
                "estimated_mins": 16,
                "business_scenario": "Translate the exact same 2025 Completed Category Revenue, Share %, and Rank calculation into Pandas.",
                "instructions": (
                    "1. Filter `orders` to `status == 'Completed'` and year `2025` (`order_date.str.startswith('2025')`).\n"
                    "2. Merge with `order_items` and `products[['product_id', 'category']]`.\n"
                    "3. Group by `category` (`as_index=False`) summing `line_revenue` as `revenue`.\n"
                    "4. Add `share_pct = (revenue / revenue.sum() * 100).round(2)` and `rev_rank = revenue.rank(method='dense', ascending=False).astype(int)`.\n"
                    "5. Round `revenue` to 2 decimals, sort by `rev_rank` ascending, and assign `['category', 'revenue', 'share_pct', 'rev_rank']` to `result`."
                ),
                "starter_code": "# Assign DataFrame to `result`\n",
                "reference_code": (
                    "o25 = orders[(orders['status'] == 'Completed') & (orders['order_date'].str.startswith('2025'))][['order_id']]\n"
                    "df = order_items.merge(o25, on='order_id').merge(products[['product_id', 'category']], on='product_id')\n"
                    "agg = df.groupby('category', as_index=False).agg(revenue=('line_revenue', 'sum'))\n"
                    "agg['share_pct'] = (agg['revenue'] / agg['revenue'].sum() * 100).round(2)\n"
                    "agg['rev_rank'] = agg['revenue'].rank(method='dense', ascending=False).astype(int)\n"
                    "agg['revenue'] = agg['revenue'].round(2)\n"
                    "result = agg[['category', 'revenue', 'share_pct', 'rev_rank']].sort_values('rev_rank')"
                ),
                "order_sensitive": True,
                "hints": [
                    "First build agg = df.groupby('category', as_index=False).agg(revenue=('line_revenue', 'sum')).",
                    "Compute share_pct using agg['revenue'].sum() and rev_rank using agg['revenue'].rank(method='dense', ascending=False).astype(int).",
                    (
                        "o25 = orders[(orders['status'] == 'Completed') & (orders['order_date'].str.startswith('2025'))][['order_id']]\n"
                        "df = order_items.merge(o25, on='order_id').merge(products[['product_id', 'category']], on='product_id')\n"
                        "agg = df.groupby('category', as_index=False).agg(revenue=('line_revenue', 'sum'))\n"
                        "agg['share_pct'] = (agg['revenue'] / agg['revenue'].sum() * 100).round(2)\n"
                        "agg['rev_rank'] = agg['revenue'].rank(method='dense', ascending=False).astype(int)\n"
                        "agg['revenue'] = agg['revenue'].round(2)\n"
                        "result = agg[['category', 'revenue', 'share_pct', 'rev_rank']].sort_values('rev_rank')"
                    ),
                ],
                "explanation": "Notice how Pandas' .rank(method='dense', ascending=False) mirrors SQL's DENSE_RANK() OVER (ORDER BY ... DESC) 1-to-1.",
            },
            {
                "id": "d6_c3_xls_share",
                "day": 6,
                "order": 3,
                "tool": "excel",
                "category": "synthesis",
                "difficulty": "Intermediate",
                "title": "4-Tool Synthesis (3/4 Excel): Category Completed Revenue",
                "estimated_mins": 14,
                "business_scenario": "Populate the `Completed_Revenue` summary column (`G2:G6`) per category in `F2:F6` from raw line items in `A2:D21`.",
                "instructions": (
                    "In cell `G2` (filled down `G2:G6`), write a `SUMIFS` formula over rows `2:21`:\n"
                    "- Sum `line_revenue` (`$D$2:$D$21`)\n"
                    "- Where `status` (`$B$2:$B$21`) = `\"Completed\"`\n"
                    "- And `category` (`$C$2:$C$21`) = `F2` (relative row reference!)."
                ),
                "starter_code": "=SUMIFS(",
                "reference_code": '=SUMIFS($D$2:$D$21, $B$2:$B$21, "Completed", $C$2:$C$21, F2)',
                "excel_spec": {
                    "sheets": build_category_summary_grid(),
                    "active_sheet": "Sheet1",
                    "mode": "cells",
                    "anchor_cell": "G2",
                    "target_cells": [f"G{r}" for r in range(2, 7)],
                    "required_functions": ["SUMIFS"],
                },
                "hints": [
                    "Lock the raw data ranges ($D$2:$D$21, $B$2:$B$21, $C$2:$C$21) with $, but keep F2 unlocked so each row matches its own Category!",
                    '=SUMIFS($D$2:$D$21, $B$2:$B$21, "Completed", $C$2:$C$21, F2)',
                    '=SUMIFS($D$2:$D$21, $B$2:$B$21, "Completed", $C$2:$C$21, F2)',
                ],
                "explanation": "Combining locked data columns with a relative summary key (F2) is the backbone of Excel summary reporting.",
            },
            {
                "id": "d6_c4_dax_share",
                "day": 6,
                "order": 4,
                "tool": "dax",
                "category": "synthesis",
                "difficulty": "Advanced",
                "title": "4-Tool Synthesis (4/4 DAX): 2025 Category Revenue Share",
                "estimated_mins": 16,
                "business_scenario": "Translate the exact same Category Share calculation into DAX, slicing by Year = 2025 by default.",
                "instructions": (
                    "Write a DAX measure computing each category's share (`0.0`–`1.0`) of total Completed Revenue across all categories:\n"
                    "- Use `VAR Cur = CALCULATE(SUM(fact_order_items[line_revenue]), fact_orders[status] = \"Completed\")`\n"
                    "- Use `VAR Total = CALCULATE(SUM(fact_order_items[line_revenue]), fact_orders[status] = \"Completed\", REMOVEFILTERS(dim_products[category]))`\n"
                    "- Return `DIVIDE(Cur, Total)`."
                ),
                "starter_code": "Category Share =\n",
                "reference_code": (
                    'Category Share =\n'
                    'VAR Cur = CALCULATE(SUM(fact_order_items[line_revenue]), fact_orders[status] = "Completed")\n'
                    'VAR Total = CALCULATE(\n'
                    '  SUM(fact_order_items[line_revenue]),\n'
                    '  fact_orders[status] = "Completed",\n'
                    '  REMOVEFILTERS(dim_products[category])\n'
                    ')\n'
                    'RETURN DIVIDE(Cur, Total)'
                ),
                "dax_spec": {
                    "primary_group_by": "category",
                    "primary_slicers": {"year": [2025]},
                    "test_contexts": [
                        {"group_by": "category", "slicers": {}, "label": "All Years"},
                        {"group_by": "category", "slicers": {"region": ["North"]}, "label": "Region = North"},
                    ],
                },
                "hints": [
                    "Notice how REMOVEFILTERS(dim_products[category]) plays the exact same role as SQL's OVER () or Pandas' .sum()!",
                    'DIVIDE(Cur, CALCULATE(SUM(fact_order_items[line_revenue]), fact_orders[status] = "Completed", REMOVEFILTERS(dim_products[category])))',
                    (
                        'Category Share =\n'
                        'VAR Cur = CALCULATE(SUM(fact_order_items[line_revenue]), fact_orders[status] = "Completed")\n'
                        'VAR Total = CALCULATE(SUM(fact_order_items[line_revenue]), fact_orders[status] = "Completed", REMOVEFILTERS(dim_products[category]))\n'
                        'RETURN DIVIDE(Cur, Total)'
                    ),
                ],
                "explanation": "Comparing all 4 tools side-by-side locks in the pattern: SQL OVER() == Pandas .transform('sum') == Excel SUM($G$2:$G$6) == DAX REMOVEFILTERS(col).",
            },
            {
                "id": "d6_c5_sql_incident",
                "day": 6,
                "order": 5,
                "tool": "sql",
                "category": "debug",
                "difficulty": "Advanced",
                "title": "Production Incident (SQL): Silent LEFT JOIN Filter Bug",
                "estimated_mins": 18,
                "business_scenario": "Product wants ALL 50 products listed along with their 2025 Completed units sold (0 if none). The starter query only returns ~48 products instead of 50!",
                "instructions": (
                    "Fix the broken LEFT JOIN query below so ALL 50 products in `dim_products` appear in the output:\n"
                    "- Include `product_id`, `product_name`, `category`, and `units_2025` (`COALESCE(SUM(oi.quantity), 0)`).\n"
                    "- Only count units from orders where `status = 'Completed'` AND `EXTRACT(YEAR FROM order_date) = 2025`.\n"
                    "- Sort by `units_2025` ASC, `product_id` ASC."
                ),
                "starter_code": (
                    "-- BUGGY QUERY: Returns fewer than 50 products!\n"
                    "SELECT\n"
                    "  p.product_id,\n"
                    "  p.product_name,\n"
                    "  p.category,\n"
                    "  COALESCE(SUM(oi.quantity), 0) AS units_2025\n"
                    "FROM dim_products p\n"
                    "LEFT JOIN fact_order_items oi ON p.product_id = oi.product_id\n"
                    "LEFT JOIN fact_orders o ON oi.order_id = o.order_id\n"
                    "WHERE o.status = 'Completed'\n"
                    "  AND EXTRACT(YEAR FROM o.order_date) = 2025\n"
                    "GROUP BY p.product_id, p.product_name, p.category\n"
                    "ORDER BY units_2025 ASC, p.product_id ASC;"
                ),
                "reference_code": (
                    "WITH sales_2025 AS (\n"
                    "  SELECT oi.product_id, SUM(oi.quantity) AS units\n"
                    "  FROM fact_order_items oi\n"
                    "  JOIN fact_orders o ON oi.order_id = o.order_id\n"
                    "  WHERE o.status = 'Completed' AND EXTRACT(YEAR FROM o.order_date) = 2025\n"
                    "  GROUP BY oi.product_id\n"
                    ")\n"
                    "SELECT\n"
                    "  p.product_id,\n"
                    "  p.product_name,\n"
                    "  p.category,\n"
                    "  COALESCE(s.units, 0) AS units_2025\n"
                    "FROM dim_products p\n"
                    "LEFT JOIN sales_2025 s ON p.product_id = s.product_id\n"
                    "ORDER BY units_2025 ASC, p.product_id ASC;"
                ),
                "order_sensitive": True,
                "hints": [
                    "Filtering `o.status = 'Completed'` in the outer WHERE drops rows where `o` is NULL, turning the LEFT JOIN into an INNER JOIN!",
                    "Aggregate 2025 Completed order_items in a CTE first, then LEFT JOIN dim_products to that CTE.",
                    (
                        "WITH sales_2025 AS (\n"
                        "  SELECT oi.product_id, SUM(oi.quantity) AS units\n"
                        "  FROM fact_order_items oi JOIN fact_orders o ON oi.order_id = o.order_id\n"
                        "  WHERE o.status = 'Completed' AND EXTRACT(YEAR FROM o.order_date) = 2025\n"
                        "  GROUP BY oi.product_id\n"
                        ")\n"
                        "SELECT p.product_id, p.product_name, p.category, COALESCE(s.units, 0) AS units_2025\n"
                        "FROM dim_products p LEFT JOIN sales_2025 s ON p.product_id = s.product_id\n"
                        "ORDER BY units_2025 ASC, p.product_id ASC;"
                    ),
                ],
                "explanation": "Pre-filtering and pre-aggregating the right-hand side inside a CTE before LEFT JOINing is cleaner and impossible to accidentally turn into an INNER JOIN.",
            },
            {
                "id": "d6_c6_py_incident",
                "day": 6,
                "order": 6,
                "tool": "python",
                "category": "debug",
                "difficulty": "Advanced",
                "title": "Production Incident (Python): Fix Corrupted Customer Region Averages",
                "estimated_mins": 18,
                "business_scenario": "The starter Pandas script computes average `total_spend` per customer by `region` (including customers with 0 spend as 0), EXCEPT it accidentally drops zero-spend customers AND averages at item-grain instead of customer-grain!",
                "instructions": (
                    "Fix the script so that:\n"
                    "1. First compute each customer's total Completed `line_revenue` (`cust_spend`, 0 if they have no Completed orders!).\n"
                    "2. Left-merge ALL 350 `customers[['customer_id', 'region']]` with `cust_spend`, filling missing spend with `0.0`.\n"
                    "3. Group by `region` (`as_index=False`) to get `customer_count` (count of `customer_id`) and `avg_customer_ltv` (mean of `cust_spend`, rounded to 2 decimals).\n"
                    "Sort by `avg_customer_ltv` descending and assign to `result`."
                ),
                "starter_code": (
                    "# BUGGY SCRIPT: Drops 0-order customers & averages line-items instead of customers!\n"
                    "df = customers.merge(orders[orders['status']=='Completed'], on='customer_id').merge(order_items, on='order_id')\n"
                    "result = (\n"
                    "    df.groupby('region', as_index=False)\n"
                    "      .agg(customer_count=('customer_id', 'nunique'), avg_customer_ltv=('line_revenue', 'mean'))\n"
                    "      .round(2)\n"
                    "      .sort_values('avg_customer_ltv', ascending=False)\n"
                    ")\n"
                ),
                "reference_code": (
                    "comp = order_items.merge(orders[orders['status'] == 'Completed'][['order_id', 'customer_id']], on='order_id')\n"
                    "cust_rev = comp.groupby('customer_id', as_index=False).agg(cust_spend=('line_revenue', 'sum'))\n"
                    "all_c = customers[['customer_id', 'region']].merge(cust_rev, on='customer_id', how='left')\n"
                    "all_c['cust_spend'] = all_c['cust_spend'].fillna(0.0)\n"
                    "result = (\n"
                    "    all_c.groupby('region', as_index=False)\n"
                    "         .agg(customer_count=('customer_id', 'count'), avg_customer_ltv=('cust_spend', 'mean'))\n"
                    "         .assign(avg_customer_ltv=lambda d: d['avg_customer_ltv'].round(2))\n"
                    "         .sort_values('avg_customer_ltv', ascending=False)\n"
                    ")"
                ),
                "order_sensitive": True,
                "hints": [
                    "Aggregate Completed line_revenue to customer_id grain FIRST (`cust_rev`), then left-merge `customers` onto `cust_rev`.",
                    "Fill NaN cust_spend with 0.0 before computing the regional mean!",
                    (
                        "comp = order_items.merge(orders[orders['status'] == 'Completed'][['order_id', 'customer_id']], on='order_id')\n"
                        "cust_rev = comp.groupby('customer_id', as_index=False).agg(cust_spend=('line_revenue', 'sum'))\n"
                        "all_c = customers[['customer_id', 'region']].merge(cust_rev, on='customer_id', how='left')\n"
                        "all_c['cust_spend'] = all_c['cust_spend'].fillna(0.0)\n"
                        "result = all_c.groupby('region', as_index=False).agg(customer_count=('customer_id', 'count'), avg_customer_ltv=('cust_spend', 'mean'))\n"
                        "result['avg_customer_ltv'] = result['avg_customer_ltv'].round(2)\n"
                        "result = result.sort_values('avg_customer_ltv', ascending=False)"
                    ),
                ],
                "explanation": "Never take .mean() across an un-aggregated child table when reporting parent-entity averages, and use how='left' + fillna(0) when zero-activity entities count.",
            },
        ],
        "test": {
            "id": "day6_test",
            "title": "Day 6 Cross-Tool Translation & Debugging Test",
            "duration_mins": 25,
            "pass_pct": 75,
            "description": "Closed-book 25-minute test across all 4 tools focusing on equivalent logic and bug-free execution.",
            "questions": [
                {
                    "id": "d6_t_q1",
                    "tool": "sql",
                    "title": "SQL: All Customers LTV Including Zero-Spend",
                    "prompt": (
                        "Compute Completed `lifetime_spend` (`COALESCE(ROUND(SUM(oi.line_revenue), 2), 0)`) for ALL 350 `dim_customers`, "
                        "grouped by `segment`. Return `segment`, `customer_count` (COUNT of `customer_id`), and `avg_ltv` "
                        "(`ROUND(AVG(cust_spend), 2)`), ordered by `avg_ltv` DESC."
                    ),
                    "starter_code": "WITH cust_spend AS (\n  \n)\n",
                    "reference_code": (
                        "WITH cust_rev AS (\n"
                        "  SELECT o.customer_id, SUM(oi.line_revenue) AS spend\n"
                        "  FROM fact_orders o JOIN fact_order_items oi ON o.order_id = oi.order_id\n"
                        "  WHERE o.status = 'Completed' GROUP BY o.customer_id\n"
                        "), all_c AS (\n"
                        "  SELECT c.customer_id, c.segment, COALESCE(cr.spend, 0) AS cust_spend\n"
                        "  FROM dim_customers c LEFT JOIN cust_rev cr ON c.customer_id = cr.customer_id\n"
                        ")\n"
                        "SELECT segment, COUNT(customer_id) AS customer_count, ROUND(AVG(cust_spend), 2) AS avg_ltv\n"
                        "FROM all_c GROUP BY segment ORDER BY avg_ltv DESC;"
                    ),
                    "order_sensitive": True,
                },
                {
                    "id": "d6_t_q2",
                    "tool": "python",
                    "title": "Python: Top Category Share in 2024",
                    "prompt": (
                        "For `status == 'Completed'` orders in `2024`, compute by `category`: `revenue` (sum of `line_revenue`, rounded 2) "
                        "and `share_pct` (`(revenue / total_2024_rev * 100).round(2)`). Sort by `revenue` descending, assign to `result`."
                    ),
                    "starter_code": "# Assign DataFrame to `result`\n",
                    "reference_code": (
                        "o24 = orders[(orders['status'] == 'Completed') & (orders['order_date'].str.startswith('2024'))][['order_id']]\n"
                        "df = order_items.merge(o24, on='order_id').merge(products[['product_id', 'category']], on='product_id')\n"
                        "agg = df.groupby('category', as_index=False).agg(revenue=('line_revenue', 'sum'))\n"
                        "agg['share_pct'] = (agg['revenue'] / agg['revenue'].sum() * 100).round(2)\n"
                        "agg['revenue'] = agg['revenue'].round(2)\n"
                        "result = agg.sort_values('revenue', ascending=False)"
                    ),
                    "order_sensitive": True,
                },
                {
                    "id": "d6_t_q3",
                    "tool": "excel",
                    "title": "Excel: Share of Completed Category Total",
                    "prompt": (
                        "First compute `G2`? No—assume `G2:G6` holds raw `line_revenue` in `D2:D6`? Better: in `G2` (filled down `G2:G6`), "
                        "compute each category's Completed revenue share out of ALL Completed revenue in `$D$2:$D$21` using `SUMIFS(...) / SUMIFS(...)`."
                    ),
                    "starter_code": "=",
                    "reference_code": '=SUMIFS($D$2:$D$21, $B$2:$B$21, "Completed", $C$2:$C$21, F2) / SUMIFS($D$2:$D$21, $B$2:$B$21, "Completed")',
                    "excel_spec": {
                        "sheets": build_category_summary_grid(),
                        "active_sheet": "Sheet1",
                        "mode": "cells",
                        "anchor_cell": "G2",
                        "target_cells": [f"G{r}" for r in range(2, 7)],
                        "required_functions": ["SUMIFS"],
                    },
                },
                {
                    "id": "d6_t_q4",
                    "tool": "dax",
                    "title": "DAX: Completed Revenue Share of Segment Total",
                    "prompt": (
                        "Write a DAX measure computing each `segment`'s share (`0.0`–`1.0`) of total Completed Revenue across all segments, "
                        "preserving Year and Region slicers."
                    ),
                    "starter_code": "Segment Share =\n",
                    "reference_code": (
                        'VAR Cur = CALCULATE(SUM(fact_order_items[line_revenue]), fact_orders[status] = "Completed")\n'
                        'VAR AllSeg = CALCULATE(SUM(fact_order_items[line_revenue]), fact_orders[status] = "Completed", REMOVEFILTERS(dim_customers[segment]))\n'
                        'RETURN DIVIDE(Cur, AllSeg)'
                    ),
                    "dax_spec": {
                        "primary_group_by": "segment",
                        "primary_slicers": {},
                        "test_contexts": [
                            {"group_by": "segment", "slicers": {"year": [2025], "region": ["West"]}, "label": "2025 West"},
                        ],
                    },
                },
            ],
        },
    }
