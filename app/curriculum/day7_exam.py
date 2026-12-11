"""Day 7: Closed-Book Final Practical Exam (60 min, 8 mixed challenges)."""

from __future__ import annotations

from app.curriculum.grid_helpers import (
    build_dynamic_array_grid,
    build_let_cleanup_grid,
    build_xlookup_grid,
)


def get_day7() -> dict:
    return {
        "day": 7,
        "title": "Final Practical Exam & Scorecard",
        "subtitle": "60-minute closed-book comprehensive exam across SQL, Python, Excel & DAX",
        "estimated_hours": "2.0–2.5 hrs",
        "focus_tools": ["sql", "python", "excel", "dax"],
        "revision_brief": {
            "overview": (
                "Welcome to Day 7! Before launching the 60-minute Closed-Book Final Exam, review your weakest "
                "areas in the Cheat Sheet or re-run any Day 2–6 drills you solved with hints. Once you start "
                "the Final Exam, hints and the Cheat Sheet lock completely."
            ),
            "key_concepts": [
                "SQL: Multi-CTE pipelines, window frames (LAG, DENSE_RANK), anti-joins, and fan-out prevention.",
                "Python: Vectorized cleaning, groupby().transform(), np.select(), and rolling trends.",
                "Excel: XLOOKUP / 2D INDEX-MATCH, Dynamic Arrays (FILTER/SORT), and LET/IFS/IFERROR.",
                "DAX: CALCULATE filter modifiers (REMOVEFILTERS/ALL), RANKX context transition, and Time Intelligence.",
            ],
            "common_traps": [
                "Read column names, rounding rules (2 decimals), and status filters ('Completed') carefully before submitting.",
                "In Excel, check your `$` locks before submitting column fill-down formulas.",
                "In DAX, never wrap a scalar VAR inside CALCULATE expecting it to re-evaluate.",
            ],
        },
        "challenges": [],
        "test": {
            "id": "day7_final_exam",
            "title": "Day 7 Final Practical Mastery Exam",
            "duration_mins": 60,
            "pass_pct": 75,
            "description": (
                "Comprehensive closed-book practical exam: 8 real-world tasks (2 SQL, 2 Python, 2 Excel, 2 DAX). "
                "Zero hints, Cheat Sheet locked, scored and persisted to your Independence Scorecard."
            ),
            "questions": [
                {
                    "id": "d7_f_q1",
                    "tool": "sql",
                    "title": "SQL 1: Top 3 Categories per Region by 2025 Completed Revenue",
                    "prompt": (
                        "For `status = 'Completed'` orders in `2025`, compute `revenue` (`ROUND(SUM(line_revenue), 2)`) per `region` and `category`.\n"
                        "Rank categories inside each `region` using `DENSE_RANK() OVER (PARTITION BY region ORDER BY SUM(line_revenue) DESC)` as `reg_rank`.\n"
                        "Keep `reg_rank <= 3`. Return `region`, `category`, `revenue`, `reg_rank`, ordered by `region` ASC, `reg_rank` ASC."
                    ),
                    "starter_code": "WITH reg_cat AS (\n  \n)\n",
                    "reference_code": (
                        "WITH reg_cat AS (\n"
                        "  SELECT\n"
                        "    c.region,\n"
                        "    p.category,\n"
                        "    ROUND(SUM(oi.line_revenue), 2) AS revenue,\n"
                        "    DENSE_RANK() OVER (PARTITION BY c.region ORDER BY SUM(oi.line_revenue) DESC) AS reg_rank\n"
                        "  FROM fact_orders o\n"
                        "  JOIN fact_order_items oi ON o.order_id = oi.order_id\n"
                        "  JOIN dim_customers c ON o.customer_id = c.customer_id\n"
                        "  JOIN dim_products p ON oi.product_id = p.product_id\n"
                        "  JOIN dim_date d ON o.order_date = d.full_date\n"
                        "  WHERE o.status = 'Completed' AND d.year = 2025\n"
                        "  GROUP BY c.region, p.category\n"
                        ")\n"
                        "SELECT region, category, revenue, reg_rank\n"
                        "FROM reg_cat WHERE reg_rank <= 3 ORDER BY region ASC, reg_rank ASC;"
                    ),
                    "order_sensitive": True,
                },
                {
                    "id": "d7_f_q2",
                    "tool": "sql",
                    "title": "SQL 2: Clean raw_orders_messy & Compute Avg Order Value by Status",
                    "prompt": (
                        "Deduplicate `raw_orders_messy` by `order_id` keeping latest `updated_at DESC, raw_id DESC`.\n"
                        "Keep rows with `quantity > 0`. Normalize `status` via `UPPER(TRIM(status))` as `clean_status` and parse `gross_amount` (strip `$` and `,` -> DOUBLE).\n"
                        "Return `clean_status`, `order_count` (COUNT), and `avg_gross` (`ROUND(AVG(clean_amt), 2)`), ordered by `order_count` DESC."
                    ),
                    "starter_code": "WITH dedup AS (\n  \n)\n",
                    "reference_code": (
                        "WITH dedup AS (\n"
                        "  SELECT *, ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY updated_at DESC, raw_id DESC) AS rn\n"
                        "  FROM raw_orders_messy\n"
                        ")\n"
                        "SELECT\n"
                        "  UPPER(TRIM(status)) AS clean_status,\n"
                        "  COUNT(*) AS order_count,\n"
                        "  ROUND(AVG(CAST(REPLACE(REPLACE(gross_amount, '$', ''), ',', '') AS DOUBLE)), 2) AS avg_gross\n"
                        "FROM dedup\n"
                        "WHERE rn = 1 AND quantity > 0\n"
                        "GROUP BY UPPER(TRIM(status))\n"
                        "ORDER BY order_count DESC;"
                    ),
                    "order_sensitive": True,
                },
                {
                    "id": "d7_f_q3",
                    "tool": "python",
                    "title": "Python 1: Order-Grain Revenue & Shipping Summary by Year",
                    "prompt": (
                        "Without shipping fan-out: pre-aggregate `order_items` to `order_id` (`order_rev = sum(line_revenue)`).\n"
                        "Merge with `orders[orders['status'] == 'Completed']` and extract `year = pd.to_datetime(order_date).dt.year`.\n"
                        "Group by `year` (`as_index=False`) to get `orders_count` (count of `order_id`), `total_revenue` (sum of `order_rev`, rounded 2), "
                        "and `total_shipping` (sum of `shipping_cost`, rounded 2). Sort by `year` ascending, assign to `result`."
                    ),
                    "starter_code": "# Assign DataFrame to `result`\n",
                    "reference_code": (
                        "item_agg = order_items.groupby('order_id', as_index=False).agg(order_rev=('line_revenue', 'sum'))\n"
                        "comp = orders[orders['status'] == 'Completed'].merge(item_agg, on='order_id')\n"
                        "comp['year'] = pd.to_datetime(comp['order_date']).dt.year\n"
                        "result = (\n"
                        "    comp.groupby('year', as_index=False)\n"
                        "        .agg(orders_count=('order_id', 'count'), total_revenue=('order_rev', 'sum'), total_shipping=('shipping_cost', 'sum'))\n"
                        "        .assign(\n"
                        "            total_revenue=lambda d: d['total_revenue'].round(2),\n"
                        "            total_shipping=lambda d: d['total_shipping'].round(2),\n"
                        "        )\n"
                        "        .sort_values('year')\n"
                        ")"
                    ),
                    "order_sensitive": True,
                },
                {
                    "id": "d7_f_q4",
                    "tool": "python",
                    "title": "Python 2: Customer Spend Cohort Buckets via np.select",
                    "prompt": (
                        "Compute 2025 Completed spend (`spend_2025`) per `customer_id` (including 0-spend customers from `customers` via left merge + `fillna(0)`!).\n"
                        "Bucket all 350 customers with `np.select`: `>= 1500` -> `'VIP'`, `> 0` -> `'Active'`, default `'Inactive'` as `status_2025`.\n"
                        "Group by `status_2025` (`as_index=False`) with `customer_count` (count of `customer_id`) and `total_spend` (sum of `spend_2025`, rounded 2), "
                        "sorted by `total_spend` descending. Assign to `result`."
                    ),
                    "starter_code": "# Assign DataFrame to `result`\n",
                    "reference_code": (
                        "o25 = orders[(orders['status'] == 'Completed') & (orders['order_date'].str.startswith('2025'))][['order_id', 'customer_id']]\n"
                        "c25 = order_items.merge(o25, on='order_id').groupby('customer_id', as_index=False).agg(spend_2025=('line_revenue', 'sum'))\n"
                        "all_c = customers[['customer_id']].merge(c25, on='customer_id', how='left')\n"
                        "all_c['spend_2025'] = all_c['spend_2025'].fillna(0.0)\n"
                        "all_c['status_2025'] = np.select([all_c['spend_2025'] >= 1500, all_c['spend_2025'] > 0], ['VIP', 'Active'], default='Inactive')\n"
                        "result = (\n"
                        "    all_c.groupby('status_2025', as_index=False)\n"
                        "         .agg(customer_count=('customer_id', 'count'), total_spend=('spend_2025', 'sum'))\n"
                        "         .assign(total_spend=lambda d: d['total_spend'].round(2))\n"
                        "         .sort_values('total_spend', ascending=False)\n"
                        ")"
                    ),
                    "order_sensitive": True,
                },
                {
                    "id": "d7_f_q5",
                    "tool": "excel",
                    "title": "Excel 1: Dynamic FILTER + SORT (Completed Electronics)",
                    "prompt": (
                        "In cell `H2` (spill mode), extract all rows from `A2:F17` where `B2:B17 = \"Completed\"` AND `D2:D17 = \"Electronics\"`, "
                        "sorted by column `5` (`line_revenue`) descending (`-1`)."
                    ),
                    "starter_code": "=SORT(FILTER(",
                    "reference_code": '=SORT(FILTER(A2:F17, (B2:B17="Completed")*(D2:D17="Electronics")), 5, -1)',
                    "excel_spec": {
                        "sheets": build_dynamic_array_grid(),
                        "active_sheet": "Sheet1",
                        "mode": "spill",
                        "anchor_cell": "H2",
                        "required_functions": ["FILTER", "SORT"],
                    },
                },
                {
                    "id": "d7_f_q6",
                    "tool": "excel",
                    "title": "Excel 2: XLOOKUP + LET Margin Dollars",
                    "prompt": (
                        "On `Sheet1` (`F2` filled down `F2:F9`), use `XLOOKUP` to get `unit_cost` from `Products!$A$2:$A$13` -> `Products!$D$2:$D$13` "
                        "for `B2`, multiply by `D2` (`quantity`), and subtract from `E2` (`line_revenue`) to compute line margin dollars!"
                    ),
                    "starter_code": "=E2 - D2 * XLOOKUP(",
                    "reference_code": "=E2 - D2 * XLOOKUP(B2, Products!$A$2:$A$13, Products!$D$2:$D$13)",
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
                    "id": "d7_f_q7",
                    "tool": "dax",
                    "title": "DAX 1: Dynamic Category Rank (Ignoring Grand Total)",
                    "prompt": (
                        "Write a DAX measure that ranks `dim_products[category]` (1 = highest) by Completed `line_revenue`, "
                        "and returns `BLANK()` on the Grand Total row using `HASONEVALUE`."
                    ),
                    "starter_code": "Category Rank =\n",
                    "reference_code": (
                        'IF(\n'
                        '  HASONEVALUE(dim_products[category]),\n'
                        '  RANKX(ALL(dim_products[category]), CALCULATE(SUM(fact_order_items[line_revenue]), fact_orders[status] = "Completed"))\n'
                        ')'
                    ),
                    "dax_spec": {
                        "primary_group_by": "category",
                        "primary_slicers": {},
                        "test_contexts": [
                            {"group_by": "category", "slicers": {"year": [2024], "region": ["North"]}, "label": "2024 North"},
                        ],
                    },
                },
                {
                    "id": "d7_f_q8",
                    "tool": "dax",
                    "title": "DAX 2: YoY Completed Gross Margin Growth %",
                    "prompt": (
                        "Compute Year-over-Year percentage growth in Completed Gross Margin (`line_revenue - line_cost`) using "
                        "`SAMEPERIODLASTYEAR(dim_date[full_date])` and `DIVIDE`."
                    ),
                    "starter_code": "YoY Margin Growth % =\n",
                    "reference_code": (
                        'VAR CurM = CALCULATE(SUMX(fact_order_items, fact_order_items[line_revenue] - fact_order_items[line_cost]), fact_orders[status] = "Completed")\n'
                        'VAR PYM = CALCULATE(SUMX(fact_order_items, fact_order_items[line_revenue] - fact_order_items[line_cost]), fact_orders[status] = "Completed", SAMEPERIODLASTYEAR(dim_date[full_date]))\n'
                        'RETURN DIVIDE(CurM - PYM, PYM)'
                    ),
                    "dax_spec": {
                        "primary_group_by": "year",
                        "primary_slicers": {},
                        "test_contexts": [
                            {"group_by": "year", "slicers": {"category": ["Apparel"]}, "label": "Apparel YoY"},
                        ],
                    },
                },
            ],
        },
    }
