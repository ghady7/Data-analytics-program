"""Day 3: Intermediate-to-Advanced Python (Pandas & NumPy) Mastery."""

from __future__ import annotations


def get_day3() -> dict:
    return {
        "day": 3,
        "title": "Advanced Python (Pandas & NumPy)",
        "subtitle": "Dirty ETL Pipelines, groupby().transform(), Vectorized np.select, Reshaping, Rolling Trends & Bug Fixing",
        "estimated_hours": "2.5–3.0 hrs",
        "focus_tools": ["python"],
        "revision_brief": {
            "overview": (
                "Day 3 builds fluency in idiomatic Pandas & NumPy analytics: method chaining, cleaning real messy "
                "data without loops, broadcasting group totals with .transform(), vectorized segmentation with np.select(), "
                "pivot tables, rolling time-series metrics, and fixing silent Pandas index/broadcasting traps."
            ),
            "key_concepts": [
                "Dirty Pipeline: sort_values('updated_at') -> drop_duplicates('order_id', keep='last') -> str.strip().str.title() -> pd.to_datetime(..., format='mixed').",
                "groupby().transform('sum'): Broadcasts each group's total back onto every row so you can compute row / group_total cleanly.",
                "np.select(conditions, choices, default=...): Clean, fast multi-branch bucketing (replaces nested if/else & .apply).",
                "pivot_table & melt: Reshape long-to-wide and wide-to-long effortlessly.",
            ],
            "common_traps": [
                "Using .apply(lambda row: ..., axis=1) or .iterrows() when vectorized NumPy/Pandas works 50x faster.",
                "Forgetting `format='mixed'` in pd.to_datetime() when dates mix YYYY-MM-DD and MM/DD/YYYY.",
                "Mutating a filtered DataFrame slice without .copy() or forgetting to reset index after groupby().",
            ],
        },
        "challenges": [
            {
                "id": "d3_c1_dirty_etl",
                "day": 3,
                "order": 1,
                "tool": "python",
                "category": "core",
                "difficulty": "Intermediate",
                "title": "Dirty Data Pipeline: Clean & Deduplicate raw_orders_messy",
                "estimated_mins": 20,
                "business_scenario": "Ingest `raw_orders_messy` into a clean regional summary by fixing duplicates, currency strings, mixed whitespace/casing, and negative quantities.",
                "instructions": (
                    "Write a vectorized Pandas pipeline on `raw_orders_messy`:\n"
                    "1. Sort by `['updated_at', 'raw_id']` ascending and drop duplicates on `order_id` keeping `'last'`.\n"
                    "2. Filter out rows where `quantity <= 0`.\n"
                    "3. Clean `region` (`str.strip().str.title()`) and `status` (`str.strip().str.title()`), then keep `status == 'Completed'`.\n"
                    "4. Clean `gross_amount` by stripping `$` and `,` and casting to `float`.\n"
                    "5. Group by `region` (`as_index=False`) to get `order_count` (count of `order_id`) and `total_gross` (sum of cleaned `gross_amount`, rounded to 2 decimals).\n"
                    "Sort by `total_gross` descending and assign to `result`."
                ),
                "starter_code": (
                    "# Available: raw_orders_messy, pd, np\n"
                    "# Assign final DataFrame to `result`\n"
                    "result = None\n"
                ),
                "reference_code": (
                    "clean = (\n"
                    "    raw_orders_messy\n"
                    "    .sort_values(['updated_at', 'raw_id'])\n"
                    "    .drop_duplicates(subset=['order_id'], keep='last')\n"
                    "    .copy()\n"
                    ")\n"
                    "clean['region'] = clean['region'].str.strip().str.title()\n"
                    "clean['status'] = clean['status'].str.strip().str.title()\n"
                    "clean['clean_amount'] = clean['gross_amount'].astype(str).str.replace(r'[$,]', '', regex=True).astype(float)\n"
                    "clean = clean[(clean['quantity'] > 0) & (clean['status'] == 'Completed')]\n"
                    "result = (\n"
                    "    clean.groupby('region', as_index=False)\n"
                    "         .agg(order_count=('order_id', 'count'), total_gross=('clean_amount', 'sum'))\n"
                    "         .assign(total_gross=lambda d: d['total_gross'].round(2))\n"
                    "         .sort_values('total_gross', ascending=False)\n"
                    ")"
                ),
                "order_sensitive": True,
                "forbid_patterns": [(r"iterrows|itertuples", "Avoid row-by-row loops; use vectorized string/Pandas methods.")],
                "hints": [
                    "Sort by ['updated_at', 'raw_id'] and call .drop_duplicates(subset=['order_id'], keep='last') BEFORE filtering status/quantity.",
                    "Strip currency formatting via .str.replace(r'[$,]', '', regex=True).astype(float).",
                    (
                        "clean = raw_orders_messy.sort_values(['updated_at', 'raw_id']).drop_duplicates(subset=['order_id'], keep='last').copy()\n"
                        "clean['region'] = clean['region'].str.strip().str.title()\n"
                        "clean['status'] = clean['status'].str.strip().str.title()\n"
                        "clean['clean_amount'] = clean['gross_amount'].astype(str).str.replace(r'[$,]', '', regex=True).astype(float)\n"
                        "clean = clean[(clean['quantity'] > 0) & (clean['status'] == 'Completed')]\n"
                        "result = clean.groupby('region', as_index=False).agg(order_count=('order_id', 'count'), total_gross=('clean_amount', 'sum'))\n"
                        "result['total_gross'] = result['total_gross'].round(2)\n"
                        "result = result.sort_values('total_gross', ascending=False)"
                    ),
                ],
                "explanation": "Cleaning raw staging feeds in a deterministic order (dedup -> normalize -> filter -> aggregate) prevents stale duplicates from leaking into KPIs.",
            },
            {
                "id": "d3_c2_transform_share",
                "day": 3,
                "order": 2,
                "tool": "python",
                "category": "core",
                "difficulty": "Intermediate",
                "title": "groupby().transform(): Product Share % of Category Revenue",
                "estimated_mins": 18,
                "business_scenario": "Identify the top 2 revenue-generating products per category along with each product's percentage share of its category total.",
                "instructions": (
                    "1. Merge `order_items`, `orders[orders['status']=='Completed']`, and `products`.\n"
                    "2. Aggregate `product_rev` (sum of `line_revenue`) by `['category', 'product_name']`.\n"
                    "3. Using `.groupby('category')['product_rev'].transform('sum')`, compute `pct_of_category = (product_rev / cat_total * 100).round(2)`.\n"
                    "4. Rank products within each category (`groupby('category')['product_rev'].rank(method='dense', ascending=False)`) and keep top 2 (`rank <= 2`).\n"
                    "5. Round `product_rev` to 2 decimals, return columns `['category', 'product_name', 'product_rev', 'pct_of_category']`, sorted by `['category', 'product_rev']` (`[True, False]`), in `result`."
                ),
                "starter_code": "# Assign final DataFrame to `result`\n",
                "reference_code": (
                    "df = (\n"
                    "    order_items\n"
                    "    .merge(orders[orders['status'] == 'Completed'][['order_id']], on='order_id')\n"
                    "    .merge(products[['product_id', 'product_name', 'category']], on='product_id')\n"
                    ")\n"
                    "agg = df.groupby(['category', 'product_name'], as_index=False).agg(product_rev=('line_revenue', 'sum'))\n"
                    "cat_total = agg.groupby('category')['product_rev'].transform('sum')\n"
                    "agg['pct_of_category'] = (agg['product_rev'] / cat_total * 100).round(2)\n"
                    "agg['rnk'] = agg.groupby('category')['product_rev'].rank(method='dense', ascending=False)\n"
                    "result = (\n"
                    "    agg[agg['rnk'] <= 2]\n"
                    "    .assign(product_rev=lambda d: d['product_rev'].round(2))\n"
                    "    [['category', 'product_name', 'product_rev', 'pct_of_category']]\n"
                    "    .sort_values(['category', 'product_rev'], ascending=[True, False])\n"
                    ")"
                ),
                "order_sensitive": True,
                "required_patterns": [(r"\.transform\(", "Use groupby().transform() to compute category totals without an extra merge.")],
                "hints": [
                    "First aggregate to (category, product_name) grain, then call agg.groupby('category')['product_rev'].transform('sum').",
                    "Use agg.groupby('category')['product_rev'].rank(method='dense', ascending=False) <= 2 to filter top 2 per category.",
                    (
                        "df = order_items.merge(orders[orders['status'] == 'Completed'][['order_id']], on='order_id').merge(products[['product_id', 'product_name', 'category']], on='product_id')\n"
                        "agg = df.groupby(['category', 'product_name'], as_index=False).agg(product_rev=('line_revenue', 'sum'))\n"
                        "cat_total = agg.groupby('category')['product_rev'].transform('sum')\n"
                        "agg['pct_of_category'] = (agg['product_rev'] / cat_total * 100).round(2)\n"
                        "agg['rnk'] = agg.groupby('category')['product_rev'].rank(method='dense', ascending=False)\n"
                        "result = agg[agg['rnk'] <= 2].assign(product_rev=lambda d: d['product_rev'].round(2))[['category', 'product_name', 'product_rev', 'pct_of_category']].sort_values(['category', 'product_rev'], ascending=[True, False])"
                    ),
                ],
                "explanation": ".transform('sum') aligns the group total directly with the original DataFrame's index, eliminating a boilerplate merge.",
            },
            {
                "id": "d3_c3_np_select",
                "day": 3,
                "order": 3,
                "tool": "python",
                "category": "core",
                "difficulty": "Intermediate",
                "title": "Vectorized Tiering with np.select: Customer LTV Segments",
                "estimated_mins": 16,
                "business_scenario": "CRM needs every customer with Completed orders bucketed into Platinum / Gold / Silver / Bronze tiers based on lifetime Completed spend.",
                "instructions": (
                    "1. Merge `order_items` and `orders[orders['status'] == 'Completed']`, and sum `line_revenue` per `customer_id` (`ltv`).\n"
                    "2. Use `np.select` to assign `ltv_tier`:\n"
                    "   - `ltv >= 5000` -> `'Platinum'`\n"
                    "   - `ltv >= 2500` -> `'Gold'`\n"
                    "   - `ltv >= 1000` -> `'Silver'`\n"
                    "   - else -> `'Bronze'`\n"
                    "3. Group by `ltv_tier` (`as_index=False`) to compute `customer_count` (count of `customer_id`) and `tier_revenue` (sum of `ltv`, rounded to 2 decimals).\n"
                    "Sort by `tier_revenue` descending and assign to `result`."
                ),
                "starter_code": "# Use np.select (no .apply or loops!)\n",
                "reference_code": (
                    "df = order_items.merge(orders[orders['status'] == 'Completed'][['order_id', 'customer_id']], on='order_id')\n"
                    "cust = df.groupby('customer_id', as_index=False).agg(ltv=('line_revenue', 'sum'))\n"
                    "conds = [cust['ltv'] >= 5000, cust['ltv'] >= 2500, cust['ltv'] >= 1000]\n"
                    "choices = ['Platinum', 'Gold', 'Silver']\n"
                    "cust['ltv_tier'] = np.select(conds, choices, default='Bronze')\n"
                    "result = (\n"
                    "    cust.groupby('ltv_tier', as_index=False)\n"
                    "        .agg(customer_count=('customer_id', 'count'), tier_revenue=('ltv', 'sum'))\n"
                    "        .assign(tier_revenue=lambda d: d['tier_revenue'].round(2))\n"
                    "        .sort_values('tier_revenue', ascending=False)\n"
                    ")"
                ),
                "order_sensitive": True,
                "forbid_patterns": [(r"\.apply\(|iterrows", "Use vectorized np.select instead of .apply() or loops.")],
                "required_patterns": [(r"np\.select\(", "Use np.select() for multi-branch tiering.")],
                "hints": [
                    "Aggregate customer LTV first: df.groupby('customer_id', as_index=False).agg(ltv=('line_revenue', 'sum')).",
                    "Pass conditions ordered highest-to-lowest into np.select([ltv>=5000, ltv>=2500, ltv>=1000], ['Platinum', 'Gold', 'Silver'], default='Bronze').",
                    (
                        "df = order_items.merge(orders[orders['status'] == 'Completed'][['order_id', 'customer_id']], on='order_id')\n"
                        "cust = df.groupby('customer_id', as_index=False).agg(ltv=('line_revenue', 'sum'))\n"
                        "cust['ltv_tier'] = np.select([cust['ltv'] >= 5000, cust['ltv'] >= 2500, cust['ltv'] >= 1000], ['Platinum', 'Gold', 'Silver'], default='Bronze')\n"
                        "result = cust.groupby('ltv_tier', as_index=False).agg(customer_count=('customer_id', 'count'), tier_revenue=('ltv', 'sum'))\n"
                        "result['tier_revenue'] = result['tier_revenue'].round(2)\n"
                        "result = result.sort_values('tier_revenue', ascending=False)"
                    ),
                ],
                "explanation": "np.select evaluates conditions in order (just like SQL CASE WHEN) across whole NumPy arrays without Python loop overhead.",
            },
            {
                "id": "d3_c4_pivot_reshape",
                "day": 3,
                "order": 4,
                "tool": "python",
                "category": "core",
                "difficulty": "Intermediate",
                "title": "Pivot Table Cross-Tab: Category x Region Gross Margin",
                "estimated_mins": 16,
                "business_scenario": "Executives want a clean Category-by-Region matrix of Completed gross margin dollars.",
                "instructions": (
                    "1. Merge `order_items`, `orders[orders['status']=='Completed']`, `customers[['customer_id', 'region']]`, and `products[['product_id', 'category']]`.\n"
                    "2. Compute `margin = line_revenue - line_cost`.\n"
                    "3. Create a `pd.pivot_table` with `index='category'`, `columns='region'`, `values='margin'`, `aggfunc='sum'`, `fill_value=0`.\n"
                    "4. Round all numeric values to 2 decimals, call `.reset_index()`, clear `columns.name = None`, sort by `category` ascending, and assign to `result`."
                ),
                "starter_code": "# Assign final DataFrame to `result`\n",
                "reference_code": (
                    "df = (\n"
                    "    order_items\n"
                    "    .merge(orders[orders['status'] == 'Completed'][['order_id', 'customer_id']], on='order_id')\n"
                    "    .merge(customers[['customer_id', 'region']], on='customer_id')\n"
                    "    .merge(products[['product_id', 'category']], on='product_id')\n"
                    ")\n"
                    "df['margin'] = df['line_revenue'] - df['line_cost']\n"
                    "piv = pd.pivot_table(df, index='category', columns='region', values='margin', aggfunc='sum', fill_value=0).round(2).reset_index()\n"
                    "piv.columns.name = None\n"
                    "result = piv.sort_values('category')"
                ),
                "order_sensitive": True,
                "required_patterns": [(r"pivot_table\(", "Use pd.pivot_table().")],
                "hints": [
                    "After merging, compute df['margin'] = df['line_revenue'] - df['line_cost'].",
                    "Use pd.pivot_table(df, index='category', columns='region', values='margin', aggfunc='sum', fill_value=0).round(2).reset_index().",
                    (
                        "df = order_items.merge(orders[orders['status'] == 'Completed'][['order_id', 'customer_id']], on='order_id').merge(customers[['customer_id', 'region']], on='customer_id').merge(products[['product_id', 'category']], on='product_id')\n"
                        "df['margin'] = df['line_revenue'] - df['line_cost']\n"
                        "piv = pd.pivot_table(df, index='category', columns='region', values='margin', aggfunc='sum', fill_value=0).round(2).reset_index()\n"
                        "piv.columns.name = None\n"
                        "result = piv.sort_values('category')"
                    ),
                ],
                "explanation": "Setting piv.columns.name = None and calling .reset_index() turns a pivot table back into a clean flat DataFrame ready for export or grading.",
            },
            {
                "id": "d3_c5_timeseries_rolling",
                "day": 3,
                "order": 5,
                "tool": "python",
                "category": "core",
                "difficulty": "Advanced",
                "title": "Time Series: 2024 Monthly Revenue, 3M Rolling Avg & MoM %",
                "estimated_mins": 20,
                "business_scenario": "Compute 2024 monthly Completed revenue, a 3-month rolling average, and month-over-month % growth in Pandas.",
                "instructions": (
                    "1. Merge `order_items` with `orders[orders['status']=='Completed']`.\n"
                    "2. Parse `order_date` with `pd.to_datetime`, filter to year `2024`, and derive `year_month = order_date.dt.to_period('M').astype(str)`.\n"
                    "3. Group by `year_month` (`as_index=False`), summing `line_revenue` as `revenue`, sorted ascending by `year_month`.\n"
                    "4. Add `rolling_3m = revenue.rolling(3, min_periods=1).mean().round(2)` and `mom_pct = (revenue.pct_change() * 100).round(2)`.\n"
                    "5. Round `revenue` to 2 decimals and assign DataFrame `['year_month', 'revenue', 'rolling_3m', 'mom_pct']` to `result`."
                ),
                "starter_code": "# Assign final DataFrame to `result`\n",
                "reference_code": (
                    "df = order_items.merge(orders[orders['status'] == 'Completed'][['order_id', 'order_date']], on='order_id')\n"
                    "df['dt'] = pd.to_datetime(df['order_date'])\n"
                    "df = df[df['dt'].dt.year == 2024].copy()\n"
                    "df['year_month'] = df['dt'].dt.to_period('M').astype(str)\n"
                    "monthly = df.groupby('year_month', as_index=False).agg(revenue=('line_revenue', 'sum')).sort_values('year_month')\n"
                    "monthly['rolling_3m'] = monthly['revenue'].rolling(3, min_periods=1).mean().round(2)\n"
                    "monthly['mom_pct'] = (monthly['revenue'].pct_change() * 100).round(2)\n"
                    "monthly['revenue'] = monthly['revenue'].round(2)\n"
                    "result = monthly[['year_month', 'revenue', 'rolling_3m', 'mom_pct']]"
                ),
                "order_sensitive": True,
                "required_patterns": [(r"\.rolling\(", "Use .rolling() for the 3-month moving average."), (r"\.pct_change\(", "Use .pct_change() for MoM %.")],
                "hints": [
                    "Sort monthly rows by year_month BEFORE calling .rolling() and .pct_change()!",
                    "Use .rolling(3, min_periods=1).mean() so Jan and Feb 2024 still compute partial averages instead of NaN.",
                    (
                        "df = order_items.merge(orders[orders['status'] == 'Completed'][['order_id', 'order_date']], on='order_id')\n"
                        "df['dt'] = pd.to_datetime(df['order_date'])\n"
                        "df = df[df['dt'].dt.year == 2024].copy()\n"
                        "df['year_month'] = df['dt'].dt.to_period('M').astype(str)\n"
                        "monthly = df.groupby('year_month', as_index=False).agg(revenue=('line_revenue', 'sum')).sort_values('year_month')\n"
                        "monthly['rolling_3m'] = monthly['revenue'].rolling(3, min_periods=1).mean().round(2)\n"
                        "monthly['mom_pct'] = (monthly['revenue'].pct_change() * 100).round(2)\n"
                        "monthly['revenue'] = monthly['revenue'].round(2)\n"
                        "result = monthly[['year_month', 'revenue', 'rolling_3m', 'mom_pct']]"
                    ),
                ],
                "explanation": "Always sort chronologically before window operations like .rolling() or .pct_change(), and keep rounding for the final display step.",
            },
            {
                "id": "d3_c6_debug_pandas",
                "day": 3,
                "order": 6,
                "tool": "python",
                "category": "debug",
                "difficulty": "Advanced",
                "title": "Debug Broken Pandas: Fix Fan-Out & Missing Left Join Rows",
                "estimated_mins": 18,
                "business_scenario": "The starter script attempts to compute 2025 total `revenue` and `shipping_total` by `segment` (including segments/customers cleanly), but fails with fan-out shipping AND drops orders improperly.",
                "instructions": (
                    "Fix the buggy Python script below for `status == 'Completed'` orders in `2025`:\n"
                    "- Pre-aggregate `order_items` to `order_id` (`order_rev = sum(line_revenue)`) BEFORE merging with `orders` so `shipping_cost` is never duplicated!\n"
                    "- Merge `customers[['customer_id', 'segment']]`.\n"
                    "- Group by `segment` (`as_index=False`) to get `order_count` (count of `order_id`), `total_revenue` (sum of `order_rev`, rounded 2), and `total_shipping` (sum of `shipping_cost`, rounded 2).\n"
                    "Sort by `total_revenue` descending and assign to `result`."
                ),
                "starter_code": (
                    "# BUGGY SCRIPT: Fix the shipping fan-out!\n"
                    "o25 = orders[(orders['status'] == 'Completed') & (orders['order_date'].str.startswith('2025'))]\n"
                    "merged = o25.merge(order_items, on='order_id').merge(customers[['customer_id', 'segment']], on='customer_id')\n"
                    "result = (\n"
                    "    merged.groupby('segment', as_index=False)\n"
                    "          .agg(order_count=('order_id', 'count'), total_revenue=('line_revenue', 'sum'), total_shipping=('shipping_cost', 'sum'))\n"
                    "          .round(2)\n"
                    "          .sort_values('total_revenue', ascending=False)\n"
                    ")\n"
                ),
                "reference_code": (
                    "o25 = orders[(orders['status'] == 'Completed') & (orders['order_date'].str.startswith('2025'))]\n"
                    "item_agg = order_items.groupby('order_id', as_index=False).agg(order_rev=('line_revenue', 'sum'))\n"
                    "merged = o25.merge(item_agg, on='order_id').merge(customers[['customer_id', 'segment']], on='customer_id')\n"
                    "result = (\n"
                    "    merged.groupby('segment', as_index=False)\n"
                    "          .agg(order_count=('order_id', 'count'), total_revenue=('order_rev', 'sum'), total_shipping=('shipping_cost', 'sum'))\n"
                    "          .assign(\n"
                    "              total_revenue=lambda d: d['total_revenue'].round(2),\n"
                    "              total_shipping=lambda d: d['total_shipping'].round(2),\n"
                    "          )\n"
                    "          .sort_values('total_revenue', ascending=False)\n"
                    ")"
                ),
                "order_sensitive": True,
                "hints": [
                    "Just like SQL join fan-out, merging order-level shipping_cost with item-level order_items duplicates shipping_cost per item AND inflates order_count!",
                    "Create item_agg = order_items.groupby('order_id', as_index=False).agg(order_rev=('line_revenue', 'sum')) before merging with o25.",
                    (
                        "o25 = orders[(orders['status'] == 'Completed') & (orders['order_date'].str.startswith('2025'))]\n"
                        "item_agg = order_items.groupby('order_id', as_index=False).agg(order_rev=('line_revenue', 'sum'))\n"
                        "merged = o25.merge(item_agg, on='order_id').merge(customers[['customer_id', 'segment']], on='customer_id')\n"
                        "result = merged.groupby('segment', as_index=False).agg(order_count=('order_id', 'count'), total_revenue=('order_rev', 'sum'), total_shipping=('shipping_cost', 'sum'))\n"
                        "result['total_revenue'] = result['total_revenue'].round(2)\n"
                        "result['total_shipping'] = result['total_shipping'].round(2)\n"
                        "result = result.sort_values('total_revenue', ascending=False)"
                    ),
                ],
                "explanation": "Data grain mismatch happens in Pandas merges exactly like SQL joins—always align grains before summing header-level columns.",
            },
        ],
        "test": {
            "id": "day3_test",
            "title": "Day 3 Python (Pandas & NumPy) Test",
            "duration_mins": 20,
            "pass_pct": 75,
            "description": "Closed-book 20-minute Pandas & NumPy practical test.",
            "questions": [
                {
                    "id": "d3_t_q1",
                    "tool": "python",
                    "title": "Vectorized Margin Tier Summary",
                    "prompt": (
                        "Merge `order_items` with `orders[orders['status'] == 'Completed'][['order_id']]`.\n"
                        "Compute `margin_pct = (line_revenue - line_cost) / line_revenue`.\n"
                        "Use `np.select` to create `margin_band`: `>= 0.55` -> `'High'`, `>= 0.40` -> `'Medium'`, default `'Low'`.\n"
                        "Group by `margin_band` (`as_index=False`) to get `items` (count of `order_item_id`) and `revenue` (sum of `line_revenue`, rounded 2), sorted by `revenue` descending. Assign to `result`."
                    ),
                    "starter_code": "# Assign DataFrame to `result`\n",
                    "reference_code": (
                        "df = order_items.merge(orders[orders['status'] == 'Completed'][['order_id']], on='order_id')\n"
                        "mp = (df['line_revenue'] - df['line_cost']) / df['line_revenue']\n"
                        "df['margin_band'] = np.select([mp >= 0.55, mp >= 0.40], ['High', 'Medium'], default='Low')\n"
                        "result = (\n"
                        "    df.groupby('margin_band', as_index=False)\n"
                        "      .agg(items=('order_item_id', 'count'), revenue=('line_revenue', 'sum'))\n"
                        "      .assign(revenue=lambda d: d['revenue'].round(2))\n"
                        "      .sort_values('revenue', ascending=False)\n"
                        ")"
                    ),
                    "order_sensitive": True,
                },
                {
                    "id": "d3_t_q2",
                    "tool": "python",
                    "title": "Anti-Merge: Zero-Order Customers Count by Region",
                    "prompt": (
                        "Find all customers in `customers` who have NO matching rows in `orders`.\n"
                        "Group them by `region` (`as_index=False`) with column `zero_order_count` (count of `customer_id`), sorted by `region` ascending. Assign to `result`."
                    ),
                    "starter_code": "# Assign DataFrame to `result`\n",
                    "reference_code": (
                        "zero = customers[~customers['customer_id'].isin(orders['customer_id'])]\n"
                        "result = zero.groupby('region', as_index=False).agg(zero_order_count=('customer_id', 'count')).sort_values('region')"
                    ),
                    "order_sensitive": True,
                },
                {
                    "id": "d3_t_q3",
                    "tool": "python",
                    "title": "Discount Impact via transform()",
                    "prompt": (
                        "On `order_items` merged with `orders[orders['status'] == 'Completed'][['order_id']]` and `products[['product_id', 'category']]`, "
                        "compute total `line_revenue` by `category` (`as_index=False`, column `revenue`), then add `pct_share = (revenue / revenue.sum() * 100).round(2)`.\n"
                        "Round `revenue` to 2 decimals, sort by `revenue` descending, assign to `result`."
                    ),
                    "starter_code": "# Assign DataFrame to `result`\n",
                    "reference_code": (
                        "df = order_items.merge(orders[orders['status'] == 'Completed'][['order_id']], on='order_id').merge(products[['product_id', 'category']], on='product_id')\n"
                        "agg = df.groupby('category', as_index=False).agg(revenue=('line_revenue', 'sum'))\n"
                        "agg['pct_share'] = (agg['revenue'] / agg['revenue'].sum() * 100).round(2)\n"
                        "agg['revenue'] = agg['revenue'].round(2)\n"
                        "result = agg.sort_values('revenue', ascending=False)"
                    ),
                    "order_sensitive": True,
                },
            ],
        },
    }
