"""Day 5: Intermediate-to-Advanced DAX Mastery."""

from __future__ import annotations


def get_day5() -> dict:
    return {
        "day": 5,
        "title": "Advanced DAX & Filter Context",
        "subtitle": "Row vs Filter Context, CALCULATE Overrides, ALL/ALLEXCEPT, RANKX, Time Intelligence & Bug Fixing",
        "estimated_hours": "2.5–3.0 hrs",
        "focus_tools": ["dax"],
        "revision_brief": {
            "overview": (
                "DAX is deceptively simple until Filter Context, Context Transition, and Time Intelligence collide. "
                "Today trains your mental model on live NovaCart Pivot Tables + Slicers so you see Grand Totals and "
                "slicer interactions recalculate in real time."
            ),
            "key_concepts": [
                "Row vs Filter Context: SUMX(fact_order_items, fact_order_items[quantity] * RELATED(dim_products[unit_cost])) iterates rows; CALCULATE(...) modifies filter context.",
                "Filter Overrides vs KEEPFILTERS: CALCULATE([Rev], dim_products[category] = \"Electronics\") OVERWRITES any Category slicer/row filter; KEEPFILTERS(...) intersects instead.",
                "ALL / REMOVEFILTERS / ALLEXCEPT: Strip specific filters from the denominator to calculate % of Total cleanly.",
                "VAR / RETURN: A VAR captures its value in the CURRENT context before CALCULATE runs—never expect a VAR defined outside CALCULATE to recalculate inside it!",
            ],
            "common_traps": [
                "Writing RANKX(dim_products[category], ...) without ALL(dim_products[category]) — every row returns Rank 1!",
                "Defining `VAR Rev = [Completed Revenue]` BEFORE `CALCULATE(..., SAMEPERIODLASTYEAR(...))` and passing `Rev` inside `CALCULATE` (it stays current year!).",
                "Using `/` instead of `DIVIDE(num, den)` and hitting Infinity or NaN on blank categories.",
            ],
        },
        "challenges": [
            {
                "id": "d5_c1_sumx_related",
                "day": 5,
                "order": 1,
                "tool": "dax",
                "category": "core",
                "difficulty": "Intermediate",
                "title": "Iterators & Relationships: Completed Gross Margin %",
                "estimated_mins": 15,
                "business_scenario": "Compute Completed Gross Margin % dynamically across Categories, Regions, and Years using safe division.",
                "instructions": (
                    "Write a DAX measure for Completed Gross Margin % (`(Completed Revenue - Completed Cost) / Completed Revenue`):\n"
                    "- Filter strictly to `fact_orders[status] = \"Completed\"`.\n"
                    "- Use `VAR` / `RETURN` and `DIVIDE(...)` so zero/blank denominators return `BLANK()` safely."
                ),
                "starter_code": "Completed Margin % =\nVAR Rev =\n",
                "reference_code": (
                    'Completed Margin % =\n'
                    'VAR Rev = CALCULATE(SUM(fact_order_items[line_revenue]), fact_orders[status] = "Completed")\n'
                    'VAR Cost = CALCULATE(SUM(fact_order_items[line_cost]), fact_orders[status] = "Completed")\n'
                    'RETURN DIVIDE(Rev - Cost, Rev)'
                ),
                "dax_spec": {
                    "primary_group_by": "category",
                    "primary_slicers": {},
                    "test_contexts": [
                        {"group_by": "category", "slicers": {"year": [2024]}, "label": "Year = 2024"},
                        {"group_by": "region", "slicers": {"segment": ["Corporate"]}, "label": "Region x Corporate"},
                    ],
                    "required_patterns": [(r"DIVIDE\s*\(", "Use DIVIDE() for safe zero-denominator handling.")],
                },
                "hints": [
                    "Define VAR Rev and VAR Cost using CALCULATE(..., fact_orders[status] = \"Completed\").",
                    "Return DIVIDE(Rev - Cost, Rev).",
                    (
                        'Completed Margin % =\n'
                        'VAR Rev = CALCULATE(SUM(fact_order_items[line_revenue]), fact_orders[status] = "Completed")\n'
                        'VAR Cost = CALCULATE(SUM(fact_order_items[line_cost]), fact_orders[status] = "Completed")\n'
                        'RETURN DIVIDE(Rev - Cost, Rev)'
                    ),
                ],
                "explanation": "Evaluating Rev and Cost as separate CALCULATE VARs keeps the code clean, prevents repeating expressions, and handles blank totals safely via DIVIDE.",
            },
            {
                "id": "d5_c2_calc_override",
                "day": 5,
                "order": 2,
                "tool": "dax",
                "category": "core",
                "difficulty": "Intermediate",
                "title": "CALCULATE Filter Override: % of All Categories",
                "estimated_mins": 18,
                "business_scenario": "In a Category Pivot Table, show each Category's share of total Completed Revenue across ALL categories (Grand Total should equal `1.0`).",
                "instructions": (
                    "Write a DAX measure computing each category's share of all-category Completed Revenue:\n"
                    "- Numerator: Completed Revenue in current filter context.\n"
                    "- Denominator: Completed Revenue with `REMOVEFILTERS(dim_products[category])` (or `ALL(dim_products[category])`).\n"
                    "- Divide safely using `DIVIDE(...)`.\n"
                    "Verify that toggling the `Year` slicer still recalculates the denominator for that selected year!"
                ),
                "starter_code": "% of Category Total =\n",
                "reference_code": (
                    '% of Category Total =\n'
                    'VAR CurRev = CALCULATE(SUM(fact_order_items[line_revenue]), fact_orders[status] = "Completed")\n'
                    'VAR AllCatRev = CALCULATE(\n'
                    '  SUM(fact_order_items[line_revenue]),\n'
                    '  fact_orders[status] = "Completed",\n'
                    '  REMOVEFILTERS(dim_products[category])\n'
                    ')\n'
                    'RETURN DIVIDE(CurRev, AllCatRev)'
                ),
                "dax_spec": {
                    "primary_group_by": "category",
                    "primary_slicers": {},
                    "test_contexts": [
                        {"group_by": "category", "slicers": {"year": [2025]}, "label": "Year = 2025"},
                        {"group_by": "category", "slicers": {"region": ["West"]}, "label": "Region = West"},
                    ],
                    "required_patterns": [(r"(ALL|REMOVEFILTERS|ALLEXCEPT)\s*\(", "Use ALL, REMOVEFILTERS, or ALLEXCEPT on category.")],
                },
                "hints": [
                    "Use REMOVEFILTERS(dim_products[category]) or ALL(dim_products[category])—NOT ALL(fact_order_items), which would wipe out Year and Region slicers too!",
                    "Inside the denominator CALCULATE, include BOTH fact_orders[status] = \"Completed\" AND REMOVEFILTERS(dim_products[category]).",
                    (
                        '% of Category Total =\n'
                        'VAR CurRev = CALCULATE(SUM(fact_order_items[line_revenue]), fact_orders[status] = "Completed")\n'
                        'VAR AllCatRev = CALCULATE(SUM(fact_order_items[line_revenue]), fact_orders[status] = "Completed", REMOVEFILTERS(dim_products[category]))\n'
                        'RETURN DIVIDE(CurRev, AllCatRev)'
                    ),
                ],
                "explanation": "Scoping REMOVEFILTERS strictly to dim_products[category] preserves active slicers (like Year and Region) while clearing only the Category row filter.",
            },
            {
                "id": "d5_c3_allexcept",
                "day": 5,
                "order": 3,
                "tool": "dax",
                "category": "core",
                "difficulty": "Advanced",
                "title": "ALLEXCEPT vs ALL: Enterprise Share of Segment Total",
                "estimated_mins": 18,
                "business_scenario": "Compute Completed Revenue strictly for the `Enterprise` segment, ignoring `dim_customers[region]` filters while keeping date/product filters intact.",
                "instructions": (
                    "Write a DAX measure returning Completed Revenue for `dim_customers[segment] = \"Enterprise\"` across all regions (i.e., remove filters on `dim_customers[region]`, or use `ALLEXCEPT(dim_customers, dim_customers[segment])`)."
                ),
                "starter_code": "Enterprise All-Region Rev =\n",
                "reference_code": (
                    'Enterprise All-Region Rev =\n'
                    'CALCULATE(\n'
                    '  SUM(fact_order_items[line_revenue]),\n'
                    '  fact_orders[status] = "Completed",\n'
                    '  REMOVEFILTERS(dim_customers[region]),\n'
                    '  dim_customers[segment] = "Enterprise"\n'
                    ')'
                ),
                "dax_spec": {
                    "primary_group_by": "region",
                    "primary_slicers": {},
                    "test_contexts": [
                        {"group_by": "region", "slicers": {"year": [2024]}, "label": "Year = 2024 by Region"},
                        {"group_by": "category", "slicers": {"region": ["North"]}, "label": "Category when Region=North"},
                    ],
                },
                "hints": [
                    "Inside CALCULATE, apply fact_orders[status] = \"Completed\", dim_customers[segment] = \"Enterprise\", and clear region filters via REMOVEFILTERS(dim_customers[region]).",
                    'CALCULATE(SUM(fact_order_items[line_revenue]), fact_orders[status] = "Completed", REMOVEFILTERS(dim_customers[region]), dim_customers[segment] = "Enterprise")',
                    (
                        'Enterprise All-Region Rev =\n'
                        'CALCULATE(\n'
                        '  SUM(fact_order_items[line_revenue]),\n'
                        '  fact_orders[status] = "Completed",\n'
                        '  REMOVEFILTERS(dim_customers[region]),\n'
                        '  dim_customers[segment] = "Enterprise"\n'
                        ')'
                    ),
                ],
                "explanation": "Combining a filter removal (REMOVEFILTERS) with a column override (segment = \"Enterprise\") lets you build fixed-benchmark KPIs that still respond to Year and Category slicers.",
            },
            {
                "id": "d5_c4_rankx",
                "day": 5,
                "order": 4,
                "tool": "dax",
                "category": "core",
                "difficulty": "Advanced",
                "title": "RANKX + Context Transition: Dynamic Category Rank",
                "estimated_mins": 20,
                "business_scenario": "Rank each product category from 1 (highest) to 5 (lowest) by Completed Revenue—dynamically respecting Year and Region slicers!",
                "instructions": (
                    "Write a DAX measure using `RANKX`:\n"
                    "- First argument: `ALL(dim_products[category])` (so every category compares against all categories, not just itself!).\n"
                    "- Second argument: `CALCULATE(SUM(fact_order_items[line_revenue]), fact_orders[status] = \"Completed\")` (context transition computes each category's revenue!).\n"
                    "Note: Notice what happens to the Grand Total row in a real DAX visual; our grader validates every Category row and Grand Total."
                ),
                "starter_code": "Category Rank =\nRANKX(\n  ALL(dim_products[category]),\n",
                "reference_code": (
                    'Category Rank =\n'
                    'IF(\n'
                    '  HASONEVALUE(dim_products[category]),\n'
                    '  RANKX(\n'
                    '    ALL(dim_products[category]),\n'
                    '    CALCULATE(SUM(fact_order_items[line_revenue]), fact_orders[status] = "Completed")\n'
                    '  )\n'
                    ')'
                ),
                "dax_spec": {
                    "primary_group_by": "category",
                    "primary_slicers": {},
                    "test_contexts": [
                        {"group_by": "category", "slicers": {"year": [2025]}, "label": "Year = 2025"},
                        {"group_by": "category", "slicers": {"region": ["East"]}, "label": "Region = East"},
                    ],
                    "required_patterns": [(r"RANKX\s*\(", "Use RANKX().")],
                },
                "hints": [
                    "Wrap RANKX inside IF(HASONEVALUE(dim_products[category]), ...) so the Grand Total row returns BLANK() instead of rank 1!",
                    'RANKX(ALL(dim_products[category]), CALCULATE(SUM(fact_order_items[line_revenue]), fact_orders[status] = "Completed"))',
                    (
                        'Category Rank =\n'
                        'IF(\n'
                        '  HASONEVALUE(dim_products[category]),\n'
                        '  RANKX(\n'
                        '    ALL(dim_products[category]),\n'
                        '    CALCULATE(SUM(fact_order_items[line_revenue]), fact_orders[status] = "Completed")\n'
                        '  )\n'
                        ')'
                    ),
                ],
                "explanation": "HASONEVALUE hides meaningless ranks on Grand Total rows, while CALCULATE triggers context transition inside RANKX's row loop.",
            },
            {
                "id": "d5_c5_time_intel",
                "day": 5,
                "order": 5,
                "tool": "dax",
                "category": "core",
                "difficulty": "Advanced",
                "title": "Time Intelligence: YoY Completed Revenue Growth %",
                "estimated_mins": 20,
                "business_scenario": "Compare each Year/Quarter's Completed Revenue against the exact same period last year (`SAMEPERIODLASTYEAR`).",
                "instructions": (
                    "Write a DAX measure for YoY Completed Revenue Growth %:\n"
                    "- `VAR CurRev = CALCULATE(SUM(fact_order_items[line_revenue]), fact_orders[status] = \"Completed\")`\n"
                    "- `VAR PYRev = CALCULATE(SUM(fact_order_items[line_revenue]), fact_orders[status] = \"Completed\", SAMEPERIODLASTYEAR(dim_date[full_date]))`\n"
                    "- Return `DIVIDE(CurRev - PYRev, PYRev)`."
                ),
                "starter_code": "YoY Growth % =\n",
                "reference_code": (
                    'YoY Growth % =\n'
                    'VAR CurRev = CALCULATE(SUM(fact_order_items[line_revenue]), fact_orders[status] = "Completed")\n'
                    'VAR PYRev = CALCULATE(\n'
                    '  SUM(fact_order_items[line_revenue]),\n'
                    '  fact_orders[status] = "Completed",\n'
                    '  SAMEPERIODLASTYEAR(dim_date[full_date])\n'
                    ')\n'
                    'RETURN DIVIDE(CurRev - PYRev, PYRev)'
                ),
                "dax_spec": {
                    "primary_group_by": "year",
                    "primary_slicers": {},
                    "test_contexts": [
                        {"group_by": "year", "slicers": {"category": ["Electronics"]}, "label": "Electronics YoY"},
                        {"group_by": "year", "slicers": {"region": ["North"]}, "label": "North Region YoY"},
                    ],
                    "required_patterns": [(r"SAMEPERIODLASTYEAR\s*\(", "Use SAMEPERIODLASTYEAR(dim_date[full_date]).")],
                },
                "hints": [
                    "Remember: never pass `CurRev` inside `CALCULATE(..., SAMEPERIODLASTYEAR(...))`! Variables are immutable constants.",
                    "Compute PYRev with CALCULATE(SUM(fact_order_items[line_revenue]), fact_orders[status] = \"Completed\", SAMEPERIODLASTYEAR(dim_date[full_date])).",
                    (
                        'YoY Growth % =\n'
                        'VAR CurRev = CALCULATE(SUM(fact_order_items[line_revenue]), fact_orders[status] = "Completed")\n'
                        'VAR PYRev = CALCULATE(SUM(fact_order_items[line_revenue]), fact_orders[status] = "Completed", SAMEPERIODLASTYEAR(dim_date[full_date]))\n'
                        'RETURN DIVIDE(CurRev - PYRev, PYRev)'
                    ),
                ],
                "explanation": "In 2023 (the first year in NovaCart), PYRev is BLANK so DIVIDE returns BLANK cleanly without errors, while 2024 and 2025 show true YoY growth.",
            },
            {
                "id": "d5_c6_debug_dax",
                "day": 5,
                "order": 6,
                "tool": "dax",
                "category": "debug",
                "difficulty": "Advanced",
                "title": "Debug Broken DAX: Fix the Frozen VAR Scope Bug",
                "estimated_mins": 15,
                "business_scenario": "A teammate tried to write a `YTD Completed Revenue` measure using `VAR` + `CALCULATE(BaseRev, DATESYTD(...))`, but it returns regular non-YTD numbers (or breaks across months) because `BaseRev` was frozen before `CALCULATE`!",
                "instructions": (
                    "Inspect the buggy measure in the editor:\n"
                    "```dax\n"
                    "VAR BaseRev = CALCULATE(SUM(fact_order_items[line_revenue]), fact_orders[status] = \"Completed\")\n"
                    "RETURN CALCULATE(BaseRev, DATESYTD(dim_date[full_date]))\n"
                    "```\n"
                    "Fix it so `DATESYTD(dim_date[full_date])` genuinely modifies the filter context of the summation (either pass the expression/measure `[Completed Revenue]` directly inside `CALCULATE`, or move `CALCULATE` inside the `VAR`)."
                ),
                "starter_code": (
                    "-- BUGGY MEASURE: BaseRev is a constant before CALCULATE runs!\n"
                    "YTD Completed Rev =\n"
                    "VAR BaseRev = CALCULATE(SUM(fact_order_items[line_revenue]), fact_orders[status] = \"Completed\")\n"
                    "RETURN CALCULATE(BaseRev, DATESYTD(dim_date[full_date]))"
                ),
                "reference_code": (
                    'YTD Completed Rev =\n'
                    'CALCULATE(\n'
                    '  SUM(fact_order_items[line_revenue]),\n'
                    '  fact_orders[status] = "Completed",\n'
                    '  DATESYTD(dim_date[full_date])\n'
                    ')'
                ),
                "dax_spec": {
                    "primary_group_by": "year_month",
                    "primary_slicers": {"year": [2024]},
                    "test_contexts": [
                        {"group_by": "year_month", "slicers": {"year": [2025], "region": ["West"]}, "label": "2025 West YTD"},
                    ],
                    "required_patterns": [(r"(DATESYTD|TOTALYTD)\s*\(", "Use DATESYTD() or TOTALYTD().")],
                },
                "hints": [
                    "A DAX VAR stores a scalar number evaluated in the outer context. Wrapping a VAR in CALCULATE(...) does NOT re-evaluate it!",
                    "Remove the frozen VAR and put SUM(fact_order_items[line_revenue]), fact_orders[status] = \"Completed\", and DATESYTD(dim_date[full_date]) directly in CALCULATE.",
                    (
                        'YTD Completed Rev =\n'
                        'CALCULATE(\n'
                        '  SUM(fact_order_items[line_revenue]),\n'
                        '  fact_orders[status] = "Completed",\n'
                        '  DATESYTD(dim_date[full_date])\n'
                        ')'
                    ),
                ],
                "explanation": "This is the #1 DAX intermediate bug: VARs are constants once evaluated. Filter-modifying CALCULATE must wrap a measure or aggregation expression, never a VAR.",
            },
        ],
        "test": {
            "id": "day5_test",
            "title": "Day 5 DAX Mastery Test",
            "duration_mins": 20,
            "pass_pct": 75,
            "description": "Closed-book 20-minute DAX assessment tested across multiple slicer contexts.",
            "questions": [
                {
                    "id": "d5_t_q1",
                    "tool": "dax",
                    "title": "DAX: Average Order Value (Completed)",
                    "prompt": (
                        "Compute Completed Average Order Value (`Completed Revenue / Distinct Completed Orders`) using `DIVIDE`, "
                        "`CALCULATE`, and `DISTINCTCOUNT(fact_orders[order_id])`."
                    ),
                    "starter_code": "Completed AOV =\n",
                    "reference_code": (
                        'VAR Rev = CALCULATE(SUM(fact_order_items[line_revenue]), fact_orders[status] = "Completed")\n'
                        'VAR Ords = CALCULATE(DISTINCTCOUNT(fact_orders[order_id]), fact_orders[status] = "Completed")\n'
                        'RETURN DIVIDE(Rev, Ords)'
                    ),
                    "dax_spec": {
                        "primary_group_by": "region",
                        "primary_slicers": {},
                        "test_contexts": [
                            {"group_by": "segment", "slicers": {"year": [2024]}, "label": "2024 by Segment"},
                        ],
                    },
                },
                {
                    "id": "d5_t_q2",
                    "tool": "dax",
                    "title": "DAX: % Share of Region Completed Revenue",
                    "prompt": (
                        "In a `region` Pivot Table, compute each Region's share (`0.0` to `1.0`) of total Completed Revenue across all regions, "
                        "preserving Year and Category slicers."
                    ),
                    "starter_code": "% of Region Total =\n",
                    "reference_code": (
                        'VAR Cur = CALCULATE(SUM(fact_order_items[line_revenue]), fact_orders[status] = "Completed")\n'
                        'VAR AllReg = CALCULATE(SUM(fact_order_items[line_revenue]), fact_orders[status] = "Completed", REMOVEFILTERS(dim_customers[region]))\n'
                        'RETURN DIVIDE(Cur, AllReg)'
                    ),
                    "dax_spec": {
                        "primary_group_by": "region",
                        "primary_slicers": {},
                        "test_contexts": [
                            {"group_by": "region", "slicers": {"year": [2025], "category": ["Electronics"]}, "label": "2025 Electronics"},
                        ],
                    },
                },
                {
                    "id": "d5_t_q3",
                    "tool": "dax",
                    "title": "DAX: Prior Year Completed Revenue",
                    "prompt": (
                        "Write a measure computing Completed Revenue for the prior year (`SAMEPERIODLASTYEAR(dim_date[full_date])`)."
                    ),
                    "starter_code": "PY Completed Rev =\n",
                    "reference_code": (
                        'CALCULATE(\n'
                        '  SUM(fact_order_items[line_revenue]),\n'
                        '  fact_orders[status] = "Completed",\n'
                        '  SAMEPERIODLASTYEAR(dim_date[full_date])\n'
                        ')'
                    ),
                    "dax_spec": {
                        "primary_group_by": "year",
                        "primary_slicers": {},
                        "test_contexts": [
                            {"group_by": "year", "slicers": {"region": ["South"]}, "label": "South Region PY"},
                        ],
                    },
                },
            ],
        },
    }
