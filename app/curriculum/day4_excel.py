"""Day 4: Advanced Excel Formulas Mastery + Mid-Week Mixed Exam."""

from __future__ import annotations

from app.curriculum.grid_helpers import (
    build_2d_matrix_grid,
    build_dynamic_array_grid,
    build_let_cleanup_grid,
    build_orders_agg_grid,
    build_xlookup_grid,
)


def get_day4() -> dict:
    return {
        "day": 4,
        "title": "Advanced Excel & Mid-Week Exam",
        "subtitle": "XLOOKUP, 2D INDEX/MATCH, Multi-Criteria SUMIFS, Dynamic Arrays (FILTER/SORT/UNIQUE), LET + Mid-Week Test",
        "estimated_hours": "2.5–3.0 hrs",
        "focus_tools": ["excel", "sql", "python"],
        "revision_brief": {
            "overview": (
                "Modern Excel analytics replaces fragile nested VLOOKUPs and manual copy-pasting with dynamic "
                "XLOOKUP, 2D INDEX/MATCH, multi-criteria SUMIFS/COUNTIFS, spilling Dynamic Arrays (FILTER, SORT, UNIQUE), "
                "and readable LET formulas."
            ),
            "key_concepts": [
                "XLOOKUP(lookup, lookup_array, return_array, [if_not_found]): Works left-to-right OR right-to-left without brittle column numbers.",
                "2D INDEX/MATCH: =INDEX(data_matrix, MATCH(row_val, row_headers, 0), MATCH(col_val, col_headers, 0)).",
                "Dynamic Arrays: FILTER(range, (cond1)*(cond2)) uses `*` for AND and `+` for OR, then wraps in SORT(..., col_idx, -1).",
                "LET(name1, val1, ..., calc): Computes each sub-expression once for speed and clarity.",
            ],
            "common_traps": [
                "Forgetting `$` absolute locks on lookup arrays ($A$2:$A$13) when filling a formula down a column.",
                "Using `AND(...)` inside `FILTER()` — `AND()` collapses an entire array to one boolean; always use `(cond1)*(cond2)` instead!",
                "Mismatched range heights in `SUMIFS` / `COUNTIFS` (e.g. F2:F19 vs B2:B20 -> #VALUE!).",
            ],
        },
        "challenges": [
            {
                "id": "d4_c1_xlookup",
                "day": 4,
                "order": 1,
                "tool": "excel",
                "category": "core",
                "difficulty": "Intermediate",
                "title": "XLOOKUP Across Sheets with Absolute Range Locking",
                "estimated_mins": 12,
                "business_scenario": "Enrich the `Sheet1` order lines with `unit_cost` from the `Products` worksheet.",
                "instructions": (
                    "Write an `XLOOKUP` formula in cell `F2` of `Sheet1` that will be filled down through `F9`:\n"
                    "- Lookup `B2` (`product_id`)\n"
                    "- Lookup array: `Products!$A$2:$A$13`\n"
                    "- Return array: `Products!$D$2:$D$13` (`unit_cost`)\n"
                    "- If not found: `0`.\n"
                    "Be sure to lock the `Products` ranges with `$` so filling down to `F9` keeps all lookups valid!"
                ),
                "starter_code": "=XLOOKUP(",
                "reference_code": "=XLOOKUP(B2, Products!$A$2:$A$13, Products!$D$2:$D$13, 0)",
                "excel_spec": {
                    "sheets": build_xlookup_grid(),
                    "active_sheet": "Sheet1",
                    "mode": "cells",
                    "anchor_cell": "F2",
                    "target_cells": [f"F{r}" for r in range(2, 10)],
                    "required_functions": ["XLOOKUP"],
                },
                "hints": [
                    "Keep `B2` relative (no $) so row 3 looks up `B3`, row 4 looks up `B4`, etc. Lock the Products lookup ranges with `$`.",
                    "=XLOOKUP(B2, Products!$A$2:$A$13, Products!$D$2:$D$13, 0)",
                    "=XLOOKUP(B2, Products!$A$2:$A$13, Products!$D$2:$D$13, 0)",
                ],
                "explanation": "Mixed relative/absolute referencing (relative B2 + absolute $A$2:$A$13) is the single most important habit when dragging Excel formulas.",
            },
            {
                "id": "d4_c2_index_match",
                "day": 4,
                "order": 2,
                "tool": "excel",
                "category": "core",
                "difficulty": "Intermediate",
                "title": "2D Lookup: INDEX + Double MATCH on Commission Matrix",
                "estimated_mins": 15,
                "business_scenario": "Commission rates depend on BOTH `Order_Region` (`F2:F6`) and `Customer_Segment` (`G2:G6`) from the 2D matrix in `A1:D5`.",
                "instructions": (
                    "In cell `I2` (filled down to `I6`), use `INDEX` and two `MATCH` functions to pull the exact commission rate:\n"
                    "- Data matrix: `$B$2:$D$5`\n"
                    "- Row lookup: match `F2` against `$A$2:$A$5` (exact match `0`)\n"
                    "- Column lookup: match `G2` against `$B$1:$D$1` (exact match `0`)."
                ),
                "starter_code": "=INDEX(",
                "reference_code": "=INDEX($B$2:$D$5, MATCH(F2, $A$2:$A$5, 0), MATCH(G2, $B$1:$D$1, 0))",
                "excel_spec": {
                    "sheets": build_2d_matrix_grid(),
                    "active_sheet": "Sheet1",
                    "mode": "cells",
                    "anchor_cell": "I2",
                    "target_cells": [f"I{r}" for r in range(2, 7)],
                    "required_functions": ["INDEX", "MATCH"],
                },
                "hints": [
                    "INDEX(array, row_num, col_num): pass MATCH(F2, $A$2:$A$5, 0) as row_num and MATCH(G2, $B$1:$D$1, 0) as col_num.",
                    "=INDEX($B$2:$D$5, MATCH(F2, $A$2:$A$5, 0), MATCH(G2, $B$1:$D$1, 0))",
                    "=INDEX($B$2:$D$5, MATCH(F2, $A$2:$A$5, 0), MATCH(G2, $B$1:$D$1, 0))",
                ],
                "explanation": "2D INDEX/MATCH/MATCH cleanly handles matrix lookups that VLOOKUP cannot solve without helper keys.",
            },
            {
                "id": "d4_c3_multi_criteria",
                "day": 4,
                "order": 3,
                "tool": "excel",
                "category": "core",
                "difficulty": "Intermediate",
                "title": "Multi-Criteria AVERAGEIFS with Numeric Threshold",
                "estimated_mins": 14,
                "business_scenario": "Find the average `line_revenue` of Completed orders where `line_revenue >= 100`.",
                "instructions": (
                    "In cell `J2` over rows `2:19` of `Sheet1`, write an `AVERAGEIFS` formula:\n"
                    "- Average range: `$F$2:$F$19` (`line_revenue`)\n"
                    "- Criteria 1: `$B$2:$B$19` equals `\"Completed\"`\n"
                    "- Criteria 2: `$F$2:$F$19` is `\">=100\"`."
                ),
                "starter_code": "=AVERAGEIFS(",
                "reference_code": '=AVERAGEIFS($F$2:$F$19, $B$2:$B$19, "Completed", $F$2:$F$19, ">=100")',
                "excel_spec": {
                    "sheets": build_orders_agg_grid(),
                    "active_sheet": "Sheet1",
                    "mode": "cells",
                    "anchor_cell": "J2",
                    "target_cells": ["J2"],
                    "required_functions": ["AVERAGEIFS"],
                },
                "hints": [
                    "In SUMIFS/AVERAGEIFS/COUNTIFS, comparison operators like >=100 must be passed as strings: \">=100\".",
                    '=AVERAGEIFS($F$2:$F$19, $B$2:$B$19, "Completed", $F$2:$F$19, ">=100")',
                    '=AVERAGEIFS($F$2:$F$19, $B$2:$B$19, "Completed", $F$2:$F$19, ">=100")',
                ],
                "explanation": "You can reuse the sum/average column ($F$2:$F$19) again as a criteria range inside AVERAGEIFS/SUMIFS to exclude small orders.",
            },
            {
                "id": "d4_c4_filter_sort",
                "day": 4,
                "order": 4,
                "tool": "excel",
                "category": "core",
                "difficulty": "Advanced",
                "title": "Dynamic Array Spill: FILTER + SORT High-Value Completed Orders",
                "estimated_mins": 18,
                "business_scenario": "Build a live dynamic extract in `H2` showing all Completed rows where `line_revenue >= 200`, sorted highest revenue first.",
                "instructions": (
                    "In anchor cell `H2` (dynamic array spill), write a `SORT(FILTER(...))` formula over `A2:F17`:\n"
                    "- Filter rows where `B2:B17 = \"Completed\"` AND `E2:E17 >= 200`.\n"
                    "- Sort by column `5` (`line_revenue`) in descending order (`-1`)."
                ),
                "starter_code": "=SORT(FILTER(",
                "reference_code": '=SORT(FILTER(A2:F17, (B2:B17="Completed")*(E2:E17>=200)), 5, -1)',
                "excel_spec": {
                    "sheets": build_dynamic_array_grid(),
                    "active_sheet": "Sheet1",
                    "mode": "spill",
                    "anchor_cell": "H2",
                    "required_functions": ["FILTER", "SORT"],
                },
                "hints": [
                    "Inside FILTER, multiply boolean conditions for AND: (B2:B17=\"Completed\")*(E2:E17>=200).",
                    "Wrap FILTER(...) inside SORT(..., 5, -1) to sort by the 5th column (line_revenue) descending.",
                    '=SORT(FILTER(A2:F17, (B2:B17="Completed")*(E2:E17>=200)), 5, -1)',
                ],
                "explanation": "Multiplying boolean arrays (1/0) inside FILTER acts as row-wise AND without collapsing the array like Excel's AND() function would.",
            },
            {
                "id": "d4_c5_unique_sort",
                "day": 4,
                "order": 5,
                "tool": "excel",
                "category": "core",
                "difficulty": "Intermediate",
                "title": "Dynamic Spill: Sorted Unique Categories",
                "estimated_mins": 12,
                "business_scenario": "Generate a dynamic, alphabetically sorted list of unique product categories from `D2:D17` for a summary table header.",
                "instructions": (
                    "In anchor cell `H2`, combine `SORT` and `UNIQUE` on `D2:D17` to spill the distinct categories sorted A -> Z (`1`)."
                ),
                "starter_code": "=SORT(UNIQUE(",
                "reference_code": "=SORT(UNIQUE(D2:D17), 1, 1)",
                "excel_spec": {
                    "sheets": build_dynamic_array_grid(),
                    "active_sheet": "Sheet1",
                    "mode": "spill",
                    "anchor_cell": "H2",
                    "required_functions": ["UNIQUE", "SORT"],
                },
                "hints": [
                    "UNIQUE(D2:D17) extracts distinct values in order of appearance.",
                    "Wrap in SORT(UNIQUE(D2:D17), 1, 1) to sort ascending.",
                    "=SORT(UNIQUE(D2:D17), 1, 1)",
                ],
                "explanation": "SORT(UNIQUE(...)) creates self-updating dimension lists that never miss new categories when raw rows grow.",
            },
            {
                "id": "d4_c6_let_ifs",
                "day": 4,
                "order": 6,
                "tool": "excel",
                "category": "core",
                "difficulty": "Advanced",
                "title": "LET + IFS + IFERROR: Safe Margin Tier Classifier",
                "estimated_mins": 18,
                "business_scenario": "Row 4 has `line_revenue = 0` (which causes `#DIV/0!` if unprotected). Classify each row's gross margin tier cleanly.",
                "instructions": (
                    "In cell `F2` (filled down `F2:F7`), write a `LET` + `IFS` + `IFERROR` formula:\n"
                    "- Compute `margin` as `IFERROR((C2 - D2) / C2, 0)`\n"
                    "- Return `\"High\"` if `margin >= 0.5`\n"
                    "- Return `\"Mid\"` if `margin >= 0.3`\n"
                    "- Otherwise return `\"Low\"` (using `TRUE, \"Low\"` at the end of `IFS`)."
                ),
                "starter_code": "=LET(",
                "reference_code": '=LET(m, IFERROR((C2-D2)/C2, 0), IFS(m>=0.5, "High", m>=0.3, "Mid", TRUE, "Low"))',
                "excel_spec": {
                    "sheets": build_let_cleanup_grid(),
                    "active_sheet": "Sheet1",
                    "mode": "cells",
                    "anchor_cell": "F2",
                    "target_cells": [f"F{r}" for r in range(2, 8)],
                    "required_functions": ["LET", "IFS", "IFERROR"],
                },
                "hints": [
                    "Define `m` once with LET: =LET(m, IFERROR((C2-D2)/C2, 0), ...).",
                    "Use IFS(m>=0.5, \"High\", m>=0.3, \"Mid\", TRUE, \"Low\") as the final LET expression.",
                    '=LET(m, IFERROR((C2-D2)/C2, 0), IFS(m>=0.5, "High", m>=0.3, "Mid", TRUE, "Low"))',
                ],
                "explanation": "LET calculates `(C2-D2)/C2` once, guards zero revenue via IFERROR, and avoids ugly nested IFs via IFS.",
            },
        ],
        "test": {
            "id": "day4_midweek_exam",
            "title": "Day 4 Mid-Week Mixed Exam (SQL + Python + Excel)",
            "duration_mins": 35,
            "pass_pct": 75,
            "description": "Closed-book 35-minute checkpoint covering Days 1–4 across SQL, Python, and Excel.",
            "questions": [
                {
                    "id": "d4_t_q1",
                    "tool": "sql",
                    "title": "SQL: Customer Lifetime Completed Spend & Rank",
                    "prompt": (
                        "Find the top 5 customers overall by lifetime Completed `line_revenue`.\n"
                        "Return columns: `customer_id`, `customer_name`, `lifetime_revenue` (`ROUND(SUM(line_revenue), 2)`), "
                        "and `spend_rank` (`DENSE_RANK() OVER (ORDER BY SUM(line_revenue) DESC)`).\n"
                        "Order by `spend_rank` ASC, `customer_id` ASC."
                    ),
                    "starter_code": "SELECT\n",
                    "reference_code": (
                        "SELECT\n"
                        "  c.customer_id,\n"
                        "  c.customer_name,\n"
                        "  ROUND(SUM(oi.line_revenue), 2) AS lifetime_revenue,\n"
                        "  DENSE_RANK() OVER (ORDER BY SUM(oi.line_revenue) DESC) AS spend_rank\n"
                        "FROM fact_orders o\n"
                        "JOIN fact_order_items oi ON o.order_id = oi.order_id\n"
                        "JOIN dim_customers c ON o.customer_id = c.customer_id\n"
                        "WHERE o.status = 'Completed'\n"
                        "GROUP BY c.customer_id, c.customer_name\n"
                        "ORDER BY spend_rank ASC, c.customer_id ASC\n"
                        "LIMIT 5;"
                    ),
                    "order_sensitive": True,
                },
                {
                    "id": "d4_t_q2",
                    "tool": "sql",
                    "title": "SQL: Return Rate % by Category (2024)",
                    "prompt": (
                        "For orders in `2024` (excluding `Cancelled`), compute by `category`: `total_orders` (distinct `order_id`), "
                        "`returned_orders` (distinct `order_id` where `status = 'Returned'`), and "
                        "`return_rate_pct` (`ROUND(returned_orders * 100.0 / total_orders, 2)`).\n"
                        "Order by `return_rate_pct` DESC, `category` ASC."
                    ),
                    "starter_code": "SELECT\n",
                    "reference_code": (
                        "SELECT\n"
                        "  p.category,\n"
                        "  COUNT(DISTINCT o.order_id) AS total_orders,\n"
                        "  COUNT(DISTINCT CASE WHEN o.status = 'Returned' THEN o.order_id END) AS returned_orders,\n"
                        "  ROUND(COUNT(DISTINCT CASE WHEN o.status = 'Returned' THEN o.order_id END) * 100.0 / COUNT(DISTINCT o.order_id), 2) AS return_rate_pct\n"
                        "FROM fact_orders o\n"
                        "JOIN fact_order_items oi ON o.order_id = oi.order_id\n"
                        "JOIN dim_products p ON oi.product_id = p.product_id\n"
                        "WHERE EXTRACT(YEAR FROM o.order_date) = 2024 AND o.status <> 'Cancelled'\n"
                        "GROUP BY p.category\n"
                        "ORDER BY return_rate_pct DESC, p.category ASC;"
                    ),
                    "order_sensitive": True,
                },
                {
                    "id": "d4_t_q3",
                    "tool": "python",
                    "title": "Python: Segment x Channel Revenue Pivot",
                    "prompt": (
                        "Filter `orders` to `status == 'Completed'`, merge with `order_items` and `customers`.\n"
                        "Build a pivot table with index `segment`, columns `channel`, values `line_revenue`, aggfunc `'sum'`, `fill_value=0`, rounded to 2 decimals, and `.reset_index()`.\n"
                        "Sort by `segment` ascending and assign to `result`."
                    ),
                    "starter_code": "# Assign DataFrame to `result`\n",
                    "reference_code": (
                        "df = (\n"
                        "    order_items\n"
                        "    .merge(orders[orders['status'] == 'Completed'][['order_id', 'customer_id', 'channel']], on='order_id')\n"
                        "    .merge(customers[['customer_id', 'segment']], on='customer_id')\n"
                        ")\n"
                        "piv = pd.pivot_table(df, index='segment', columns='channel', values='line_revenue', aggfunc='sum', fill_value=0).round(2).reset_index()\n"
                        "piv.columns.name = None\n"
                        "result = piv.sort_values('segment')"
                    ),
                    "order_sensitive": True,
                },
                {
                    "id": "d4_t_q4",
                    "tool": "excel",
                    "title": "Excel: Clean Messy Region Names (TRIM + PROPER)",
                    "prompt": (
                        "In cell `E2` (filled down `E2:E7`) of `Sheet1`, normalize `B2` (`raw_region` with extra spaces and inconsistent case) "
                        "into clean Title Case without extra whitespace."
                    ),
                    "starter_code": "=",
                    "reference_code": "=PROPER(TRIM(B2))",
                    "excel_spec": {
                        "sheets": build_let_cleanup_grid(),
                        "active_sheet": "Sheet1",
                        "mode": "cells",
                        "anchor_cell": "E2",
                        "target_cells": [f"E{r}" for r in range(2, 8)],
                        "required_functions": ["TRIM", "PROPER"],
                    },
                },
                {
                    "id": "d4_t_q5",
                    "tool": "excel",
                    "title": "Excel: 2D Commission Rate Lookup",
                    "prompt": (
                        "In cell `I2` (filled down `I2:I6`), look up the commission rate from `$B$2:$D$5` using `F2` (`Order_Region`) "
                        "and `G2` (`Customer_Segment`)."
                    ),
                    "starter_code": "=",
                    "reference_code": "=INDEX($B$2:$D$5, MATCH(F2, $A$2:$A$5, 0), MATCH(G2, $B$1:$D$1, 0))",
                    "excel_spec": {
                        "sheets": build_2d_matrix_grid(),
                        "active_sheet": "Sheet1",
                        "mode": "cells",
                        "anchor_cell": "I2",
                        "target_cells": [f"I{r}" for r in range(2, 7)],
                        "required_functions": ["INDEX", "MATCH"],
                    },
                },
            ],
        },
    }
