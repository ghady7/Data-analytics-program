"""Offline Quick Revision & Syntax Reference Cheat Sheets for SQL, Python, Excel, and DAX."""

from __future__ import annotations

from typing import Any


def get_cheatsheets() -> dict[str, Any]:
    return {
        "tools": [
            {
                "id": "sql",
                "name": "SQL (ANSI / PostgreSQL + T-SQL Notes)",
                "summary": "Beyond-beginner query architecture: CTEs, window functions, anti-joins, and safe deduplication.",
                "sections": [
                    {
                        "title": "1. Logical Query Execution Order",
                        "tags": ["execution", "where", "having", "qualify"],
                        "content": "FROM / JOIN -> WHERE -> GROUP BY -> HAVING -> WINDOW FUNCTIONS -> SELECT -> DISTINCT -> ORDER BY -> LIMIT.",
                        "code": "-- WHERE filters rows BEFORE aggregation; HAVING filters groups AFTER.\n-- Window functions run AFTER GROUP BY, so wrap them in a CTE to filter on rank!",
                        "tsql_note": "Identical in T-SQL/SQL Server. Note: DuckDB supports QUALIFY, while PostgreSQL & T-SQL require wrapping window functions in a CTE.",
                    },
                    {
                        "title": "2. Window Functions & Partitioning",
                        "tags": ["window", "rank", "dense_rank", "lag", "running total"],
                        "content": "Compute rankings, running totals, and period-over-period comparisons without collapsing rows.",
                        "code": (
                            "WITH monthly AS (\n"
                            "  SELECT DATE_TRUNC('month', order_date) AS m, SUM(rev) AS rev\n"
                            "  FROM sales GROUP BY 1\n"
                            ")\n"
                            "SELECT m, rev,\n"
                            "  LAG(rev) OVER (ORDER BY m) AS prev_rev,\n"
                            "  SUM(rev) OVER (ORDER BY m ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS running_total,\n"
                            "  DENSE_RANK() OVER (ORDER BY rev DESC) AS rnk\n"
                            "FROM monthly;"
                        ),
                        "tsql_note": "In T-SQL, replace DATE_TRUNC('month', d) with DATEFROMPARTS(YEAR(d), MONTH(d), 1) or DATETRUNC(month, d) (SQL Server 2022+).",
                    },
                    {
                        "title": "3. Fan-Out Trap & Anti-Joins",
                        "tags": ["join", "fan-out", "left join", "not exists", "churn"],
                        "content": "Never sum order-level metrics (like shipping_cost) AFTER joining 1-to-many to order_items—pre-aggregate items first! For missing/churned rows, use LEFT JOIN ... WHERE right.id IS NULL or NOT EXISTS.",
                        "code": (
                            "-- Anti-join: Customers with NO Completed orders in 2025\n"
                            "SELECT c.customer_id, c.customer_name\n"
                            "FROM dim_customers c\n"
                            "LEFT JOIN fact_orders o\n"
                            "  ON o.customer_id = c.customer_id AND EXTRACT(YEAR FROM o.order_date) = 2025\n"
                            "WHERE o.order_id IS NULL;"
                        ),
                        "tsql_note": "Putting the 2025 filter in WHERE instead of ON turns a LEFT JOIN into an INNER JOIN!",
                    },
                    {
                        "title": "4. Deduplication & Messy String Cleanup",
                        "tags": ["dedup", "row_number", "trim", "coalesce", "cast"],
                        "content": "Keep the latest record per natural key using ROW_NUMBER() OVER (PARTITION BY key ORDER BY updated_at DESC).",
                        "code": (
                            "WITH ranked AS (\n"
                            "  SELECT *, ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY updated_at DESC) AS rn\n"
                            "  FROM raw_orders_messy\n"
                            ")\n"
                            "SELECT order_id, TRIM(UPPER(region)) AS region,\n"
                            "  CAST(REPLACE(REPLACE(gross_amount, '$', ''), ',', '') AS DOUBLE) AS amt,\n"
                            "  COALESCE(discount_pct, 0.0) AS discount_pct\n"
                            "FROM ranked WHERE rn = 1;"
                        ),
                        "tsql_note": "In T-SQL, use TRY_CAST(... AS DECIMAL(12,2)) and DATEPARSE/TRY_CONVERT for mixed date strings.",
                    },
                ],
            },
            {
                "id": "python",
                "name": "Python (Pandas & NumPy)",
                "summary": "Vectorized transformations, group-level transforms, reshaping, and dirty ETL pipelines.",
                "sections": [
                    {
                        "title": "1. Method Chaining & Vectorized Logic",
                        "tags": ["np.select", "np.where", "assign", "vectorized"],
                        "content": "Avoid .iterrows() and Python loops. Use np.where() for binary flags and np.select(conditions, choices, default=...) for multi-tier segmentation.",
                        "code": (
                            "conds = [df['rev'] >= 1000, df['rev'] >= 300]\n"
                            "tiers = ['High', 'Mid']\n"
                            "df['tier'] = np.select(conds, tiers, default='Low')"
                        ),
                    },
                    {
                        "title": "2. groupby().agg() vs groupby().transform()",
                        "tags": ["groupby", "transform", "agg", "share"],
                        "content": ".agg() collapses rows to 1 per group; .transform() broadcasts group totals back onto every original row (ideal for % of category share!).",
                        "code": (
                            "cat_rev = df.groupby('category')['line_revenue'].transform('sum')\n"
                            "df['pct_of_cat'] = (df['line_revenue'] / cat_rev * 100).round(2)"
                        ),
                    },
                    {
                        "title": "3. Dirty Data Cleaning Pipeline",
                        "tags": ["to_datetime", "str", "drop_duplicates", "fillna"],
                        "content": "Normalize strings with .str.strip().str.title(), strip currency symbols with .str.replace(r'[$,]', '', regex=True).astype(float), parse mixed dates with pd.to_datetime(..., format='mixed'), and deduplicate keeping latest.",
                        "code": (
                            "clean = (\n"
                            "  raw.sort_values('updated_at')\n"
                            "     .drop_duplicates(subset=['order_id'], keep='last')\n"
                            "     .assign(\n"
                            "       region=lambda d: d['region'].str.strip().str.title(),\n"
                            "       order_date=lambda d: pd.to_datetime(d['order_date'], format='mixed'),\n"
                            "       amt=lambda d: d['gross_amount'].str.replace(r'[$,]', '', regex=True).astype(float)\n"
                            "     )\n"
                            ")"
                        ),
                    },
                    {
                        "title": "4. Pivot Tables & Time-Series Rolling",
                        "tags": ["pivot_table", "resample", "rolling", "pct_change"],
                        "content": "Use pivot_table(..., aggfunc='sum', fill_value=0) for cross-tabs and set_index(date).resample('ME').sum().rolling(3).mean() for 3-month moving averages.",
                        "code": (
                            "monthly = df.set_index('order_date')['line_revenue'].resample('ME').sum()\n"
                            "ma3 = monthly.rolling(3).mean()\n"
                            "mom = monthly.pct_change() * 100"
                        ),
                    },
                ],
            },
            {
                "id": "excel",
                "name": "Excel Formulas (Modern 365 & Classic)",
                "summary": "Dynamic lookups, multi-criteria aggregation, spill arrays, and clean LET formulas.",
                "sections": [
                    {
                        "title": "1. XLOOKUP & 2D INDEX / MATCH",
                        "tags": ["xlookup", "index", "match", "lookup"],
                        "content": "Always lock lookup ranges with $ ($A$2:$A$50) when filling formulas down a column! Use XLOOKUP for clean 1D lookups with built-in not-found fallback, and INDEX/MATCH/MATCH for 2D matrices.",
                        "code": (
                            "=XLOOKUP(B2, Products!$A$2:$A$51, Products!$C$2:$C$51, \"Unknown\")\n"
                            "=INDEX($B$2:$D$5, MATCH(F2, $A$2:$A$5, 0), MATCH(G2, $B$1:$D$1, 0))"
                        ),
                    },
                    {
                        "title": "2. Multi-Criteria SUMIFS & COUNTIFS",
                        "tags": ["sumifs", "countifs", "averageifs", "criteria"],
                        "content": "Put operators inside quotes ('>=' & cell or '>=100'). All criteria ranges must have identical length.",
                        "code": "=SUMIFS($N$2:$N$100, $D$2:$D$100, \"Completed\", $E$2:$E$100, G2, $N$2:$N$100, \">=200\")",
                    },
                    {
                        "title": "3. Dynamic Arrays: FILTER, SORT, UNIQUE",
                        "tags": ["filter", "sort", "unique", "dynamic array"],
                        "content": "Combine boolean conditions with * (AND) and + (OR) inside FILTER. Wrap in SORT(..., col_idx, -1) for descending rank.",
                        "code": "=SORT(FILTER(A2:E50, (C2:C50=\"West\")*(D2:D50>=500), \"None\"), 4, -1)",
                    },
                    {
                        "title": "4. LET, IFS & IFERROR",
                        "tags": ["let", "ifs", "iferror", "trim"],
                        "content": "Use LET to avoid repeating expensive sub-expressions, IFS for clean multi-branch rules, and IFERROR for safe division.",
                        "code": (
                            "=LET(rev, D2, cost, E2, margin, IFERROR((rev-cost)/rev, 0),\n"
                            "  IFS(margin>=0.5, \"High\", margin>=0.3, \"Medium\", TRUE, \"Low\"))"
                        ),
                    },
                ],
            },
            {
                "id": "dax",
                "name": "DAX (Power BI Data Modeling)",
                "summary": "Row vs Filter context, context transition, CALCULATE overrides, ALL modifiers, and Time Intelligence.",
                "sections": [
                    {
                        "title": "1. Row Context vs Filter Context",
                        "tags": ["sumx", "related", "divide", "row context"],
                        "content": "Aggregations like SUM() obey Filter Context only. Iterators like SUMX(table, expr) create a Row Context on each row, letting you compute row-by-row math and pull dimension columns via RELATED().",
                        "code": (
                            "Net Margin = \n"
                            "SUMX(\n"
                            "  FILTER(fact_order_items, RELATED(fact_orders[status]) = \"Completed\"),\n"
                            "  fact_order_items[line_revenue] - fact_order_items[line_cost]\n"
                            ")"
                        ),
                    },
                    {
                        "title": "2. CALCULATE & Filter Modifiers",
                        "tags": ["calculate", "all", "removefilters", "allexcept", "keepfilters"],
                        "content": "CALCULATE(expr, f1, f2) modifies the Filter Context BEFORE evaluating expr. A predicate like Table[Col] = \"X\" OVERWRITES existing filters on that column (unless wrapped in KEEPFILTERS).",
                        "code": (
                            "% of All Categories = \n"
                            "VAR CurRev = SUM(fact_order_items[line_revenue])\n"
                            "VAR AllRev = CALCULATE(SUM(fact_order_items[line_revenue]), REMOVEFILTERS(dim_products[category]))\n"
                            "RETURN DIVIDE(CurRev, AllRev)"
                        ),
                    },
                    {
                        "title": "3. VAR / RETURN Scoping Trap",
                        "tags": ["var", "return", "evaluation", "context"],
                        "content": "A VAR is evaluated ONCE in the context where it is defined—never inside a later CALCULATE! Always define base VARs outside CALCULATE or wrap CALCULATE inside the VAR.",
                        "code": (
                            "YoY Growth % = \n"
                            "VAR CurRev = [Completed Revenue]\n"
                            "VAR PYRev = CALCULATE([Completed Revenue], SAMEPERIODLASTYEAR(dim_date[full_date]))\n"
                            "RETURN DIVIDE(CurRev - PYRev, PYRev)"
                        ),
                    },
                    {
                        "title": "4. RANKX & Context Transition",
                        "tags": ["rankx", "all", "context transition"],
                        "content": "RANKX iterates over a table (usually ALL(dim[col]) so ranks aren't all 1!). Inside RANKX, CALCULATE(...) triggers context transition so each row computes its own subtotal.",
                        "code": (
                            "Category Rank = \n"
                            "RANKX(ALL(dim_products[category]), CALCULATE(SUM(fact_order_items[line_revenue])))"
                        ),
                    },
                ],
            },
        ]
    }
