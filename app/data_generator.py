"""Deterministic NovaCart E-Commerce Star Schema generator + DuckDB, Excel & Power BI exports."""

from __future__ import annotations

import random
import zipfile
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

import duckdb
import numpy as np
import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
import pandas as pd

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
CSV_DIR = DATA_DIR / "csv"
EXPORTS_DIR = DATA_DIR / "exports"
DUCKDB_PATH = DATA_DIR / "novacart.duckdb"
EXCEL_EXPORT_PATH = EXPORTS_DIR / "novacart_excel_practice.xlsx"
POWERBI_ZIP_PATH = EXPORTS_DIR / "novacart_powerbi_bundle.zip"

REGIONS = ["North", "South", "East", "West"]
SEGMENTS = ["Consumer", "Corporate", "Enterprise"]
ACQ_CHANNELS = ["Organic", "Paid Search", "Email", "Referral"]
ORDER_CHANNELS = ["Web", "Mobile", "B2B"]
CATEGORIES = {
    "Electronics": [
        ("Wireless Noise-Canceling Headphones", 149.99, 68.00),
        ("4K USB-C Monitor 27-inch", 329.00, 175.00),
        ("Mechanical Keyboard Pro", 119.50, 48.00),
        ("Ergonomic Wireless Mouse", 59.99, 21.00),
        ("Portable SSD 1TB", 99.00, 46.00),
        ("Smart Fitness Watch", 189.00, 88.00),
        ("USB-C Docking Station", 139.00, 62.00),
        ("Bluetooth Portable Speaker", 79.99, 32.00),
        ("1080p Streaming Webcam", 69.00, 27.00),
        ("GaN Fast Charger 100W", 49.00, 18.00),
    ],
    "Home & Kitchen": [
        ("Programmable Espresso Machine", 249.00, 118.00),
        ("Digital Air Fryer 6Qt", 119.00, 52.00),
        ("HEPA Air Purifier", 169.00, 74.00),
        ("Cast Iron Dutch Oven", 89.00, 38.00),
        ("Stainless Pour-Over Kettle", 54.00, 21.00),
        ("Robot Vacuum Cleaner", 289.00, 145.00),
        ("Memory Foam Pillow Set", 64.00, 24.00),
        ("Chef Knife 8-inch Damascus", 95.00, 35.00),
        ("Smart LED Desk Lamp", 45.00, 17.00),
        ("Glass Food Prep Containers", 39.00, 15.00),
    ],
    "Apparel": [
        ("Merino Wool Crew Sweater", 98.00, 36.00),
        ("All-Weather Rain Jacket", 145.00, 58.00),
        ("Performance Running Shoes", 129.00, 51.00),
        ("Stretch Chino Trousers", 74.00, 26.00),
        ("Thermal Base Layer Top", 52.00, 18.00),
        ("Packable Down Vest", 110.00, 44.00),
        ("Canvas Commuter Backpack", 84.00, 31.00),
        ("Organic Cotton Hoodie", 68.00, 24.00),
        ("Polarized Aviator Sunglasses", 62.00, 19.00),
        ("Cushioned Crew Socks 6-Pack", 28.00, 9.00),
    ],
    "Sports": [
        ("Adjustable Dumbbell Pair", 219.00, 108.00),
        ("Non-Slip Cork Yoga Mat", 58.00, 20.00),
        ("Carbon Pickleball Paddle", 109.00, 42.00),
        ("Insulated Hydration Flask 32oz", 34.00, 11.00),
        ("Resistance Band Pro Kit", 44.00, 15.00),
        ("Foam Muscle Roller", 32.00, 10.00),
        ("GPS Cycling Computer", 175.00, 82.00),
        ("2-Person Ultralight Tent", 239.00, 112.00),
        ("Speed Jump Rope Alloy", 26.00, 8.00),
        ("Massage Percussion Gun", 139.00, 59.00),
    ],
    "Office": [
        ("Ergonomic Mesh Task Chair", 299.00, 142.00),
        ("Dual Monitor Gas Arm", 89.00, 34.00),
        ("Standing Desk Mat", 55.00, 20.00),
        ("Noise-Dampening Desk Pad", 29.00, 9.00),
        ("Magnetic Glass Whiteboard", 79.00, 32.00),
        ("Bamboo Laptop Riser", 42.00, 15.00),
        ("Refillable Leather Notebook", 36.00, 12.00),
        ("Document Scanner Compact", 199.00, 96.00),
        ("Cable Management Tray Kit", 31.00, 11.00),
        ("Blue-Light Blocking Glasses", 38.00, 12.00),
    ],
}

RETURN_REASONS = [
    "Damaged in transit",
    "Wrong size or fit",
    "Not as described",
    "Arrived too late",
    "Defective unit",
]

FIRST_NAMES = [
    "Ava", "Liam", "Noah", "Emma", "Sophia", "Mason", "Olivia", "Ethan",
    "Isabella", "Lucas", "Mia", "Logan", "Amelia", "James", "Harper", "Benjamin",
    "Evelyn", "Elijah", "Charlotte", "Daniel", "Aria", "Henry", "Chloe", "Jacob",
    "Nora", "Leo", "Grace", "Sebastian", "Zoe", "Mateo",
]
LAST_NAMES = [
    "Patel", "Kim", "Garcia", "Chen", "Miller", "Davis", "Rodriguez", "Martinez",
    "Hernandez", "Lopez", "Gonzalez", "Wilson", "Anderson", "Thomas", "Taylor",
    "Moore", "Jackson", "Martin", "Lee", "Perez", "Thompson", "White", "Harris",
    "Sanchez", "Clark", "Ramirez", "Lewis", "Robinson", "Walker", "Young",
]


def generate_dataframes(seed: int = 42) -> dict[str, pd.DataFrame]:
    rng = random.Random(seed)
    np_rng = np.random.default_rng(seed)

    # 1. dim_date (2023-01-01 to 2025-12-31)
    start_dt = date(2023, 1, 1)
    end_dt = date(2025, 12, 31)
    date_rows: list[dict[str, Any]] = []
    cur = start_dt
    while cur <= end_dt:
        q = (cur.month - 1) // 3 + 1
        date_rows.append(
            {
                "date_key": int(cur.strftime("%Y%m%d")),
                "full_date": cur.strftime("%Y-%m-%d"),
                "year": cur.year,
                "quarter": q,
                "quarter_label": f"{cur.year}-Q{q}",
                "month": cur.month,
                "month_name": cur.strftime("%b"),
                "year_month": cur.strftime("%Y-%m"),
                "day_of_week": cur.strftime("%A"),
                "is_weekend": cur.weekday() >= 5,
            }
        )
        cur += timedelta(days=1)
    dim_date = pd.DataFrame(date_rows)

    # 2. dim_customers (350 customers)
    # 1..285: general active pool (2023-2025)
    # 286..325: churned pool (only order in 2023-2024, zero orders in 2025)
    # 326..350: zero-order signups (never placed an order)
    customer_rows: list[dict[str, Any]] = []
    for cid in range(1, 351):
        fname = rng.choice(FIRST_NAMES)
        lname = rng.choice(LAST_NAMES)
        region = rng.choices(REGIONS, weights=[0.28, 0.22, 0.24, 0.26], k=1)[0]
        segment = rng.choices(SEGMENTS, weights=[0.58, 0.27, 0.15], k=1)[0]
        acq = rng.choices(ACQ_CHANNELS, weights=[0.40, 0.28, 0.20, 0.12], k=1)[0]
        if cid <= 285:
            signup_offset = rng.randint(0, 820)
        elif cid <= 325:
            signup_offset = rng.randint(0, 365)
        else:
            signup_offset = rng.randint(180, 950)
        sdate = start_dt + timedelta(days=signup_offset)
        customer_rows.append(
            {
                "customer_id": cid,
                "customer_name": f"{fname} {lname}",
                "email": f"{fname.lower()}.{lname.lower()}{cid}@novacart.example",
                "region": region,
                "segment": segment,
                "acquisition_channel": acq,
                "signup_date": sdate.strftime("%Y-%m-%d"),
            }
        )
    dim_customers = pd.DataFrame(customer_rows)

    # 3. dim_products (50 products across 5 categories)
    product_rows: list[dict[str, Any]] = []
    pid = 101
    for cat, items in CATEGORIES.items():
        for name, price, cost in items:
            product_rows.append(
                {
                    "product_id": pid,
                    "product_name": name,
                    "category": cat,
                    "unit_cost": round(cost, 2),
                    "list_price": round(price, 2),
                }
            )
            pid += 1
    dim_products = pd.DataFrame(product_rows)
    prod_lookup = dim_products.set_index("product_id").to_dict("index")
    cust_signup = {
        row["customer_id"]: datetime.strptime(row["signup_date"], "%Y-%m-%d").date()
        for row in customer_rows
    }
    cust_segment = {row["customer_id"]: row["segment"] for row in customer_rows}

    # Build weighted date pool across 2023-2025 (YoY growth + Q4 boost)
    all_dates = [start_dt + timedelta(days=i) for i in range((end_dt - start_dt).days + 1)]
    date_weights: list[float] = []
    for d in all_dates:
        y_mult = {2023: 1.0, 2024: 1.25, 2025: 1.48}[d.year]
        q4_mult = 1.45 if d.month in (11, 12) else (1.15 if d.month in (6, 7) else 1.0)
        date_weights.append(y_mult * q4_mult)

    # 4. fact_orders (2,000 orders)
    order_rows: list[dict[str, Any]] = []
    active_pool = list(range(1, 286))
    churned_pool = list(range(286, 326))
    pre_2025_dates = [d for d in all_dates if d.year < 2025]
    pre_2025_weights = [w for d, w in zip(all_dates, date_weights) if d.year < 2025]

    for idx in range(1, 2001):
        oid = 10000 + idx
        if idx <= 160:
            cid = rng.choice(churned_pool)
            s_date = cust_signup[cid]
            valid_dates = [d for d in pre_2025_dates if d >= s_date]
            if not valid_dates:
                valid_dates = [d for d in pre_2025_dates]
            odate = rng.choice(valid_dates)
        else:
            cid = rng.choice(active_pool)
            s_date = cust_signup[cid]
            odate = rng.choices(all_dates, weights=date_weights, k=1)[0]
            if odate < s_date:
                span = max(1, (end_dt - s_date).days)
                odate = s_date + timedelta(days=rng.randint(0, span))

        status = rng.choices(["Completed", "Returned", "Cancelled"], weights=[0.84, 0.10, 0.06], k=1)[0]
        seg = cust_segment[cid]
        if seg == "Enterprise":
            channel = rng.choices(ORDER_CHANNELS, weights=[0.35, 0.10, 0.55], k=1)[0]
        elif seg == "Corporate":
            channel = rng.choices(ORDER_CHANNELS, weights=[0.50, 0.15, 0.35], k=1)[0]
        else:
            channel = rng.choices(ORDER_CHANNELS, weights=[0.55, 0.42, 0.03], k=1)[0]

        shipping = round(rng.choice([0.0, 5.99, 9.99, 14.99, 24.99]), 2)
        order_rows.append(
            {
                "order_id": oid,
                "customer_id": cid,
                "order_date": odate.strftime("%Y-%m-%d"),
                "status": status,
                "channel": channel,
                "shipping_cost": shipping,
            }
        )
    fact_orders = pd.DataFrame(order_rows).sort_values(["order_date", "order_id"]).reset_index(drop=True)

    # 5. fact_order_items (~4,800 rows)
    item_rows: list[dict[str, Any]] = []
    item_id = 1
    product_ids = list(prod_lookup.keys())
    prod_weights = [1.4 if prod_lookup[p]["category"] == "Electronics" else 1.0 for p in product_ids]

    order_totals: dict[int, float] = {}
    order_dates_map = dict(zip(fact_orders["order_id"], fact_orders["order_date"]))
    order_status_map = dict(zip(fact_orders["order_id"], fact_orders["status"]))

    for oid in fact_orders["order_id"]:
        n_items = rng.choices([1, 2, 3, 4], weights=[0.32, 0.34, 0.22, 0.12], k=1)[0]
        chosen_prods = rng.sample(product_ids, k=n_items) if n_items <= len(product_ids) else product_ids[:n_items]
        if n_items == 1:
            chosen_prods = rng.choices(product_ids, weights=prod_weights, k=1)
        tot = 0.0
        for p in chosen_prods:
            info = prod_lookup[p]
            qty = int(np_rng.choice([1, 2, 3, 4, 5], p=[0.52, 0.25, 0.13, 0.06, 0.04]))
            disc = float(rng.choices([0.0, 0.05, 0.10, 0.15, 0.20], weights=[0.50, 0.18, 0.16, 0.10, 0.06], k=1)[0])
            unit_price = info["list_price"]
            line_rev = round(qty * unit_price * (1.0 - disc), 2)
            line_cost = round(qty * info["unit_cost"], 2)
            tot += line_rev
            item_rows.append(
                {
                    "order_item_id": item_id,
                    "order_id": int(oid),
                    "product_id": int(p),
                    "quantity": qty,
                    "unit_price": unit_price,
                    "discount_pct": disc,
                    "line_revenue": line_rev,
                    "line_cost": line_cost,
                }
            )
            item_id += 1
        order_totals[int(oid)] = round(tot, 2)

    fact_order_items = pd.DataFrame(item_rows)

    # 6. fact_returns (all Returned orders)
    return_rows: list[dict[str, Any]] = []
    ret_id = 5001
    for oid, status in order_status_map.items():
        if status == "Returned":
            odate = datetime.strptime(order_dates_map[oid], "%Y-%m-%d").date()
            rdate = min(end_dt, odate + timedelta(days=rng.randint(3, 25)))
            reason = rng.choice(RETURN_REASONS)
            refund = round(order_totals.get(oid, 50.0) * rng.choice([1.0, 1.0, 1.0, 0.5]), 2)
            return_rows.append(
                {
                    "return_id": ret_id,
                    "order_id": int(oid),
                    "return_date": rdate.strftime("%Y-%m-%d"),
                    "reason": reason,
                    "refund_amount": refund,
                }
            )
            ret_id += 1
    fact_returns = pd.DataFrame(return_rows)

    # 7. raw_orders_messy (240 rows for ETL/cleaning drills in SQL & Python)
    messy_rows: list[dict[str, Any]] = []
    base_sample = fact_orders.head(210).to_dict("records")
    cust_map = dim_customers.set_index("customer_id").to_dict("index")
    for i, rec in enumerate(base_sample):
        oid = int(rec["order_id"])
        cid = int(rec["customer_id"])
        reg = cust_map[cid]["region"]
        amt = order_totals.get(oid, 120.0)
        qty = rng.randint(1, 5)
        disc: Any = rng.choice([0.0, 0.05, 0.10, None, None])

        # Inject realistic messiness
        reg_str = reg
        if i % 5 == 0:
            reg_str = f"  {reg.lower()} "
        elif i % 7 == 0:
            reg_str = reg.upper()
        elif i % 11 == 0:
            reg_str = f" {reg.title()}  "

        status_str = rec["status"]
        if i % 6 == 0:
            status_str = status_str.lower()
        elif i % 9 == 0:
            status_str = f" {status_str.upper()}"

        amt_str = f"${amt:,.2f}" if i % 2 == 0 else f"{amt:.2f}"
        d_obj = datetime.strptime(rec["order_date"], "%Y-%m-%d")
        date_str = d_obj.strftime("%m/%d/%Y") if i % 3 == 0 else rec["order_date"]
        if i in (12, 47, 93, 145, 188):
            qty = -abs(qty)

        row_dict = {
            "raw_id": i + 1,
            "order_id": oid,
            "customer_name": cust_map[cid]["customer_name"],
            "region": reg_str,
            "order_date": date_str,
            "status": status_str,
            "quantity": qty,
            "gross_amount": amt_str,
            "discount_pct": disc,
            "updated_at": (d_obj + timedelta(hours=rng.randint(1, 12))).strftime("%Y-%m-%d %H:%M:%S"),
        }
        messy_rows.append(row_dict)

        # Exact duplicates (10 rows)
        if i in (4, 19, 33, 55, 72, 88, 104, 129, 161, 195):
            messy_rows.append(dict(row_dict))

        # Newer updated_at duplicate order_ids (15 rows)
        if i in (8, 15, 24, 41, 52, 67, 79, 98, 112, 134, 150, 168, 177, 190, 203):
            newer = dict(row_dict)
            newer["raw_id"] = 1000 + i
            newer["status"] = "Completed"
            newer["gross_amount"] = f"${amt + 15.0:,.2f}"
            newer["updated_at"] = (d_obj + timedelta(days=1, hours=4)).strftime("%Y-%m-%d %H:%M:%S")
            messy_rows.append(newer)

    # Re-number raw_id sequentially after shuffling slightly
    rng.shuffle(messy_rows)
    for idx, r in enumerate(messy_rows, start=1):
        r["raw_id"] = idx
    raw_orders_messy = pd.DataFrame(messy_rows)

    return {
        "dim_date": dim_date,
        "dim_customers": dim_customers,
        "dim_products": dim_products,
        "fact_orders": fact_orders,
        "fact_order_items": fact_order_items,
        "fact_returns": fact_returns,
        "raw_orders_messy": raw_orders_messy,
    }


def _build_excel_workbook(tables: dict[str, pd.DataFrame]) -> None:
    EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
    wb = openpyxl.Workbook()

    header_fill = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)

    def write_df_sheet(ws, df: pd.DataFrame) -> None:
        ws.append(list(df.columns))
        for cell in ws[1]:
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="center")
        for row in df.itertuples(index=False, name=None):
            ws.append([None if pd.isna(v) else v for v in row])
        for col_idx, col_name in enumerate(df.columns, start=1):
            col_letter = get_column_letter(col_idx)
            max_len = max(
                [len(str(col_name))] + [len(str(v)) for v in df.iloc[:80, col_idx - 1].tolist()]
            )
            ws.column_dimensions[col_letter].width = min(max_len + 4, 36)
        ws.freeze_panes = "A2"

    # Sheet 1: Orders_Sample (120 joined rows for Excel formulas)
    ws_orders = wb.active
    ws_orders.title = "Orders_Sample"
    joined = (
        tables["fact_order_items"]
        .merge(tables["fact_orders"], on="order_id", how="inner")
        .merge(tables["dim_customers"][["customer_id", "customer_name", "region", "segment"]], on="customer_id", how="inner")
        .merge(tables["dim_products"][["product_id", "product_name", "category", "unit_cost"]], on="product_id", how="inner")
        .sort_values(["order_date", "order_item_id"])
        .head(120)
    )
    orders_sheet_df = joined[
        [
            "order_item_id",
            "order_id",
            "order_date",
            "status",
            "region",
            "segment",
            "channel",
            "product_id",
            "product_name",
            "category",
            "quantity",
            "unit_price",
            "discount_pct",
            "line_revenue",
            "line_cost",
        ]
    ].copy()
    write_df_sheet(ws_orders, orders_sheet_df)

    # Sheet 2: Products_Lookup
    ws_prods = wb.create_sheet("Products_Lookup")
    write_df_sheet(ws_prods, tables["dim_products"])

    # Sheet 3: Rate_Matrix (2D Region x Segment Commission/Target table)
    ws_matrix = wb.create_sheet("Rate_Matrix")
    matrix_df = pd.DataFrame(
        [
            {"Region": "North", "Consumer": 0.04, "Corporate": 0.06, "Enterprise": 0.08},
            {"Region": "South", "Consumer": 0.035, "Corporate": 0.055, "Enterprise": 0.075},
            {"Region": "East", "Consumer": 0.045, "Corporate": 0.065, "Enterprise": 0.085},
            {"Region": "West", "Consumer": 0.05, "Corporate": 0.07, "Enterprise": 0.09},
        ]
    )
    write_df_sheet(ws_matrix, matrix_df)

    # Sheet 4: Messy_Data
    ws_messy = wb.create_sheet("Messy_Data")
    write_df_sheet(ws_messy, tables["raw_orders_messy"].head(60))

    # Sheet 5: Practice_Tasks (cells user can fill and optionally upload back)
    ws_tasks = wb.create_sheet("Practice_Tasks")
    ws_tasks.append(["Task_ID", "Prompt", "Your_Formula_Cell"])
    for cell in ws_tasks[1]:
        cell.fill = header_fill
        cell.font = header_font
    ws_tasks.append(["XLS_T1", "Total Completed Revenue from Orders_Sample (use SUMIFS)", ""])
    ws_tasks.append(["XLS_T2", "Count of Completed Electronics orders in West region (use COUNTIFS)", ""])
    ws_tasks.append(["XLS_T3", "2D Lookup: Commission Rate for East + Enterprise from Rate_Matrix (use INDEX/MATCH)", ""])
    ws_tasks.append(["XLS_T4", "XLOOKUP product_name for product_id 104 from Products_Lookup", ""])
    ws_tasks.column_dimensions["A"].width = 12
    ws_tasks.column_dimensions["B"].width = 72
    ws_tasks.column_dimensions["C"].width = 24

    wb.save(EXCEL_EXPORT_PATH)


def _build_powerbi_bundle(csv_paths: list[Path]) -> None:
    EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
    setup_guide = """# NovaCart Power BI Star Schema Setup Guide

1. Open Power BI Desktop -> Get Data -> Text/CSV and import:
   - dim_date.csv
   - dim_customers.csv
   - dim_products.csv
   - fact_orders.csv
   - fact_order_items.csv
   - fact_returns.csv

2. Configure Model Relationships (Model View):
   - dim_date[full_date] (1) -> (*) fact_orders[order_date]
   - dim_customers[customer_id] (1) -> (*) fact_orders[customer_id]
   - fact_orders[order_id] (1) -> (*) fact_order_items[order_id]
   - fact_orders[order_id] (1) -> (*) fact_returns[order_id]
   - dim_products[product_id] (1) -> (*) fact_order_items[product_id]

3. Mark `dim_date` as Date Table using `dim_date[full_date]` (Data type: Date).
4. Core Base Measures to build first:
   - Gross Revenue = SUM(fact_order_items[line_revenue])
   - Completed Revenue = CALCULATE(SUM(fact_order_items[line_revenue]), fact_orders[status] = "Completed")
   - Total Cost = SUM(fact_order_items[line_cost])
   - Gross Margin % = DIVIDE([Completed Revenue] - CALCULATE([Total Cost], fact_orders[status] = "Completed"), [Completed Revenue])
"""
    guide_path = EXPORTS_DIR / "powerbi_setup_guide.md"
    guide_path.write_text(setup_guide, encoding="utf-8")

    with zipfile.ZipFile(POWERBI_ZIP_PATH, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for p in csv_paths:
            if p.name != "raw_orders_messy.csv":
                zf.write(p, arcname=f"csv/{p.name}")
        zf.write(guide_path, arcname="powerbi_setup_guide.md")


def ensure_data_ready(force: bool = False) -> dict[str, pd.DataFrame]:
    """Generate CSVs, DuckDB database, Excel workbook, and Power BI zip if missing."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    CSV_DIR.mkdir(parents=True, exist_ok=True)
    EXPORTS_DIR.mkdir(parents=True, exist_ok=True)

    table_names = [
        "dim_date",
        "dim_customers",
        "dim_products",
        "fact_orders",
        "fact_order_items",
        "fact_returns",
        "raw_orders_messy",
    ]
    csv_paths = [CSV_DIR / f"{name}.csv" for name in table_names]
    all_exist = (
        DUCKDB_PATH.exists()
        and EXCEL_EXPORT_PATH.exists()
        and POWERBI_ZIP_PATH.exists()
        and all(p.exists() for p in csv_paths)
    )

    if all_exist and not force:
        return {name: pd.read_csv(CSV_DIR / f"{name}.csv") for name in table_names}

    tables = generate_dataframes(seed=42)
    for name, df in tables.items():
        df.to_csv(CSV_DIR / f"{name}.csv", index=False, encoding="utf-8")

    if DUCKDB_PATH.exists():
        DUCKDB_PATH.unlink()

    con = duckdb.connect(str(DUCKDB_PATH))
    try:
        for name, df in tables.items():
            con.register(f"tmp_{name}", df)
            if name in ("dim_date", "fact_orders", "fact_returns"):
                # Cast ISO date columns as DATE in DuckDB so date functions work naturally
                date_col = "full_date" if name == "dim_date" else ("order_date" if name == "fact_orders" else "return_date")
                cols_sql = ", ".join(
                    f"CAST({c} AS DATE) AS {c}" if c == date_col else c for c in df.columns
                )
                con.execute(f"CREATE TABLE {name} AS SELECT {cols_sql} FROM tmp_{name}")
            elif name == "dim_customers":
                cols_sql = ", ".join(
                    f"CAST({c} AS DATE) AS {c}" if c == "signup_date" else c for c in df.columns
                )
                con.execute(f"CREATE TABLE {name} AS SELECT {cols_sql} FROM tmp_{name}")
            else:
                con.execute(f"CREATE TABLE {name} AS SELECT * FROM tmp_{name}")
            con.unregister(f"tmp_{name}")
    finally:
        con.close()

    _build_excel_workbook(tables)
    _build_powerbi_bundle(csv_paths)
    return tables


if __name__ == "__main__":
    generated = ensure_data_ready(force=True)
    for tname, tdf in generated.items():
        print(f"{tname}: {len(tdf)} rows")
