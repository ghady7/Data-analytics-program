"""Deterministic Excel grid builders derived from NovaCart tables."""

from __future__ import annotations

from typing import Any

import pandas as pd

from app.data_generator import ensure_data_ready


def _joined_sample(n: int = 16) -> pd.DataFrame:
    dfs = ensure_data_ready()
    joined = (
        dfs["fact_order_items"]
        .merge(dfs["fact_orders"], on="order_id", how="inner")
        .merge(dfs["dim_customers"][["customer_id", "customer_name", "region", "segment"]], on="customer_id", how="inner")
        .merge(dfs["dim_products"][["product_id", "product_name", "category", "unit_cost"]], on="product_id", how="inner")
        .sort_values(["order_date", "order_item_id"])
    )
    return joined.head(n).reset_index(drop=True)


def build_xlookup_grid() -> dict[str, Any]:
    """Grid with Order Items on Sheet1 (missing product_name & category in E:F) + Products on Products sheet."""
    dfs = ensure_data_ready()
    prods = dfs["dim_products"].head(12)
    sample = _joined_sample(10)
    # Match products from first 12 so every lookup hits (and include 1 missing id for IFERROR/not-found test if desired)
    subset_items = (
        dfs["fact_order_items"]
        .merge(dfs["fact_orders"], on="order_id")
        .merge(dfs["dim_customers"][["customer_id", "region"]], on="customer_id")
        .query("product_id <= 112")
        .sort_values(["order_date", "order_item_id"])
        .head(8)
    )
    sheet1: list[list[Any]] = [
        ["order_id", "product_id", "region", "quantity", "line_revenue", "unit_cost_lookup"]
    ]
    for r in subset_items.itertuples(index=False):
        sheet1.append([int(r.order_id), int(r.product_id), r.region, int(r.quantity), float(r.line_revenue), None])

    products_sheet: list[list[Any]] = [["product_id", "product_name", "category", "unit_cost", "list_price"]]
    for p in prods.itertuples(index=False):
        products_sheet.append([int(p.product_id), p.product_name, p.category, float(p.unit_cost), float(p.list_price)])

    return {"Sheet1": sheet1, "Products": products_sheet}


def build_2d_matrix_grid() -> dict[str, Any]:
    """Grid for 2D INDEX/MATCH commission rate lookup."""
    sheet1: list[list[Any]] = [
        ["Region", "Consumer", "Corporate", "Enterprise", "", "Order_Region", "Customer_Segment", "Order_Rev", "Commission_Rate"],
        ["North", 0.04, 0.06, 0.08, None, "East", "Enterprise", 1250.0, None],
        ["South", 0.035, 0.055, 0.075, None, "West", "Corporate", 840.0, None],
        ["East", 0.045, 0.065, 0.085, None, "North", "Consumer", 310.0, None],
        ["West", 0.05, 0.07, 0.09, None, "South", "Enterprise", 2100.0, None],
        ["", None, None, None, None, "West", "Consumer", 495.0, None],
    ]
    return {"Sheet1": sheet1}


def build_orders_agg_grid() -> dict[str, Any]:
    """Grid with 18 realistic NovaCart order rows + summary cells on the right."""
    sample = _joined_sample(18)
    sheet1: list[list[Any]] = [
        ["order_id", "status", "region", "category", "quantity", "line_revenue", "line_cost", "", "Summary_Metric", "Result"]
    ]
    for idx, r in enumerate(sample.itertuples(index=False)):
        metric_lbl = None
        if idx == 0:
            metric_lbl = "Completed West Electronics Rev"
        sheet1.append([
            int(r.order_id),
            r.status,
            r.region,
            r.category,
            int(r.quantity),
            float(r.line_revenue),
            float(r.line_cost),
            None,
            metric_lbl,
            None,
        ])
    return {"Sheet1": sheet1}


def build_dynamic_array_grid() -> dict[str, Any]:
    """Grid for FILTER + SORT and UNIQUE + SUMIFS challenges."""
    sample = _joined_sample(16)
    sheet1: list[list[Any]] = [
        ["order_id", "status", "region", "category", "line_revenue", "line_cost", "", "Output_Start"]
    ]
    for r in sample.itertuples(index=False):
        sheet1.append([
            int(r.order_id),
            r.status,
            r.region,
            r.category,
            float(r.line_revenue),
            float(r.line_cost),
            None,
            None,
        ])
    return {"Sheet1": sheet1}


def build_let_cleanup_grid() -> dict[str, Any]:
    """Grid with messy region strings and revenue/cost columns for LET + TRIM/PROPER + IFERROR."""
    sheet1: list[list[Any]] = [
        ["order_id", "raw_region", "line_revenue", "line_cost", "clean_region", "margin_tier"],
        [10001, "  north ", 450.0, 180.0, None, None],
        [10002, "WEST  ", 320.0, 220.0, None, None],
        [10003, " east", 0.0, 0.0, None, None],
        [10004, "  SoUtH  ", 600.0, 390.0, None, None],
        [10005, "NORTH", 250.0, 90.0, None, None],
        [10006, " west ", 180.0, 140.0, None, None],
    ]
    return {"Sheet1": sheet1}


def build_category_summary_grid() -> dict[str, Any]:
    """Grid with NovaCart line items for Day 6 cross-tool Category Revenue & Share translation."""
    dfs = ensure_data_ready()
    joined = (
        dfs["fact_order_items"]
        .merge(dfs["fact_orders"], on="order_id")
        .merge(dfs["dim_products"][["product_id", "category"]], on="product_id")
        .sort_values(["order_date", "order_item_id"])
        .head(20)
    )
    cats = sorted(joined["category"].unique().tolist())
    sheet1: list[list[Any]] = [
        ["order_id", "status", "category", "line_revenue", "", "Category", "Completed_Revenue", "Share_of_Total"]
    ]
    for idx, r in enumerate(joined.itertuples(index=False)):
        cat_label = cats[idx] if idx < len(cats) else None
        sheet1.append([
            int(r.order_id),
            r.status,
            r.category,
            float(r.line_revenue),
            None,
            cat_label,
            None,
            None,
        ])
    return {"Sheet1": sheet1}
