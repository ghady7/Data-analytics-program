"""Unit tests for NovaCart data generator, SQL/Python/Excel/DAX engines, and SQLite persistence."""

from __future__ import annotations

import io
import openpyxl
import pytest

from app.data_generator import EXCEL_EXPORT_PATH, POWERBI_ZIP_PATH, ensure_data_ready
from app.database import (
    get_challenge_record,
    init_db,
    record_hint_unlock,
    record_submission,
    reset_progress,
    save_test_attempt,
    get_test_attempts,
)
from app.engines.dax_engine import evaluate_dax_pivot, grade_dax
from app.engines.excel_engine import evaluate_excel_challenge, verify_uploaded_xlsx
from app.engines.python_engine import execute_python, grade_python
from app.engines.sql_engine import execute_sql, get_schema_info, grade_sql


def test_dataset_and_exports_exist():
    tables = ensure_data_ready()
    assert len(tables["dim_date"]) == 1096
    assert len(tables["dim_customers"]) == 350
    assert len(tables["dim_products"]) == 50
    assert len(tables["fact_orders"]) == 2000
    assert len(tables["fact_order_items"]) > 3500
    assert len(tables["raw_orders_messy"]) > 200
    assert EXCEL_EXPORT_PATH.exists()
    assert POWERBI_ZIP_PATH.exists()


def test_sql_engine_safety_and_grading():
    bad = execute_sql("DROP TABLE fact_orders;")
    assert not bad["ok"]
    assert "blocked" in bad["error"].lower()

    res = execute_sql("SELECT COUNT(*) AS cnt FROM dim_customers")
    assert res["ok"]
    assert res["rows"] == [[350]]

    schema = get_schema_info()
    assert len(schema["tables"]) == 7

    g_ok = grade_sql("SELECT COUNT(*) AS cnt FROM dim_products", "SELECT COUNT(*) AS cnt FROM dim_products")
    assert g_ok["passed"]

    g_bad = grade_sql("SELECT 999 AS cnt", "SELECT COUNT(*) AS cnt FROM dim_products")
    assert not g_bad["passed"]


def test_python_engine_sandbox_and_grading():
    bad = execute_python("import os\nresult = os.listdir('.')")
    assert not bad["ok"]

    res = execute_python("result = int(customers['customer_id'].nunique())")
    assert res["ok"]
    assert res["preview"]["scalar"] == 350

    g_forbid = grade_python(
        "for _, r in products.iterrows(): pass\nresult = len(products)",
        "result = len(products)",
        forbid_patterns=[(r"iterrows", "No iterrows")],
    )
    assert not g_forbid["passed"]


def test_excel_engine_functions_and_anti_hardcode():
    spec = {
        "sheets": {
            "Sheet1": [
                ["Item", "Cat", "Qty", "Price", "Total"],
                ["A", "Tech", 2, 50, None],
                ["B", "Home", 3, 20, None],
                ["C", "Tech", 4, 25, None],
            ]
        },
        "active_sheet": "Sheet1",
        "mode": "cells",
        "anchor_cell": "E2",
        "target_cells": ["E2", "E3", "E4"],
        "reference_formula": "=C2*D2",
    }
    g_pass = evaluate_excel_challenge(spec, "=C2*D2", submit=True)
    assert g_pass["passed"]

    # Hardcoded literal must fail
    g_hard = evaluate_excel_challenge(spec, "=100", submit=True)
    assert not g_hard["passed"]

    # Dynamic spill test
    spill_spec = {
        "sheets": spec["sheets"],
        "active_sheet": "Sheet1",
        "mode": "spill",
        "anchor_cell": "F2",
        "reference_formula": '=SORT(FILTER(A2:D4, B2:B4="Tech"), 3, -1)',
    }
    g_spill = evaluate_excel_challenge(spill_spec, '=SORT(FILTER(A2:D4, B2:B4="Tech"), 3, -1)', submit=True)
    assert g_spill["passed"]
    assert g_spill["grid"][1][5] == "C"  # Qty 4 sorted before Qty 2


def test_xlsx_upload_verifier():
    wb = openpyxl.load_workbook(EXCEL_EXPORT_PATH)
    ws = wb["Practice_Tasks"]
    ws["C2"] = '=SUMIFS(Orders_Sample!N2:N121, Orders_Sample!D2:D121, "Completed")'
    ws["C3"] = '=COUNTIFS(Orders_Sample!D2:D121, "Completed", Orders_Sample!J2:J121, "Electronics", Orders_Sample!E2:E121, "West")'
    ws["C4"] = '=INDEX(Rate_Matrix!B2:D5, MATCH("East", Rate_Matrix!A2:A5, 0), MATCH("Enterprise", Rate_Matrix!B1:D1, 0))'
    ws["C5"] = '=XLOOKUP(104, Products_Lookup!A2:A51, Products_Lookup!B2:B51)'
    buf = io.BytesIO()
    wb.save(buf)
    res = verify_uploaded_xlsx(buf.getvalue())
    assert res["ok"]
    assert all(t["passed"] for t in res["tasks"])


def test_dax_engine_context_and_grading():
    piv = evaluate_dax_pivot('CALCULATE(SUM(fact_order_items[line_revenue]), fact_orders[status] = "Completed")', "category")
    assert piv["ok"]
    assert len(piv["rows"]) == 5
    assert piv["grand_total"] > 0

    # Hardcoded constant fails
    g_hard = grade_dax("500000", 'CALCULATE(SUM(fact_order_items[line_revenue]), fact_orders[status] = "Completed")')
    assert not g_hard["passed"]


def test_database_independence_tracking():
    init_db()
    reset_progress("test_dummy_1")
    rec1 = record_submission("test_dummy_1", "SELECT 1", True)
    assert rec1["best_independence"] == "solo"

    reset_progress("test_dummy_2")
    record_hint_unlock("test_dummy_2", 1)
    rec2 = record_submission("test_dummy_2", "SELECT 1", True)
    assert rec2["best_independence"] == "hint1"

    att = save_test_attempt("unit_test", 100.0, 2, 2, 45, [])
    assert att["score_pct"] == 100.0
    assert len(get_test_attempts("unit_test")) >= 1
    reset_progress("test_dummy_1")
    reset_progress("test_dummy_2")
