"""Live DuckDB SQL execution, schema inspection, and result-set auto-grader."""

from __future__ import annotations

import math
import re
import time
from datetime import date, datetime
from decimal import Decimal
from typing import Any

import duckdb

from app.data_generator import DUCKDB_PATH, ensure_data_ready

FORBIDDEN_SQL_PATTERN = re.compile(
    r"\b(DROP|DELETE|INSERT|UPDATE|ALTER|ATTACH|DETACH|COPY|CREATE|TRUNCATE|GRANT|REVOKE|CALL|EXPORT|IMPORT)\b",
    re.IGNORECASE,
)


def _strip_sql_comments(sql: str) -> str:
    no_block = re.sub(r"/\*.*?\*/", " ", sql, flags=re.DOTALL)
    no_line = re.sub(r"--[^\n]*", " ", no_block)
    return no_line.strip()


def _normalize_cell(val: Any) -> Any:
    if val is None:
        return None
    if isinstance(val, Decimal):
        return float(val)
    if isinstance(val, float):
        if math.isnan(val) or math.isinf(val):
            return None
        return round(val, 6)
    if isinstance(val, (datetime, date)):
        return val.isoformat()[:10]
    if hasattr(val, "item"):
        try:
            return _normalize_cell(val.item())
        except Exception:
            pass
    return val


def execute_sql(query: str, max_rows: int = 200) -> dict[str, Any]:
    ensure_data_ready()
    cleaned = _strip_sql_comments(query)
    if not cleaned:
        return {
            "ok": False,
            "error": "Query is empty. Write a SELECT or WITH (CTE) query.",
            "columns": [],
            "rows": [],
            "row_count": 0,
            "truncated": False,
            "execution_ms": 0.0,
        }

    # Allow multiple trailing semicolons, reject multi-statement injection
    stripped_semi = cleaned.rstrip(";").strip()
    if ";" in stripped_semi:
        return {
            "ok": False,
            "error": "Please run a single SQL statement at a time (extra semicolons found).",
            "columns": [],
            "rows": [],
            "row_count": 0,
            "truncated": False,
            "execution_ms": 0.0,
        }

    if FORBIDDEN_SQL_PATTERN.search(stripped_semi):
        return {
            "ok": False,
            "error": "Read-only sandbox: DDL/DML statements (DROP, INSERT, UPDATE, DELETE, CREATE, etc.) are blocked.",
            "columns": [],
            "rows": [],
            "row_count": 0,
            "truncated": False,
            "execution_ms": 0.0,
        }

    t0 = time.perf_counter()
    con = duckdb.connect(str(DUCKDB_PATH), read_only=True)
    try:
        rel = con.execute(stripped_semi)
        columns = [desc[0] for desc in rel.description] if rel.description else []
        raw_rows = rel.fetchall() if columns else []
        elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
        total_rows = len(raw_rows)
        truncated = total_rows > max_rows
        display_rows = [
            [_normalize_cell(cell) for cell in row]
            for row in raw_rows[:max_rows]
        ]
        all_norm_rows = [[_normalize_cell(cell) for cell in row] for row in raw_rows]
        return {
            "ok": True,
            "error": None,
            "columns": columns,
            "rows": display_rows,
            "_all_rows": all_norm_rows,
            "row_count": total_rows,
            "truncated": truncated,
            "execution_ms": elapsed_ms,
        }
    except Exception as exc:
        elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
        return {
            "ok": False,
            "error": str(exc),
            "columns": [],
            "rows": [],
            "row_count": 0,
            "truncated": False,
            "execution_ms": elapsed_ms,
        }
    finally:
        con.close()


def _cells_equal(a: Any, b: Any, float_tol: float = 0.02) -> bool:
    if a is None and b is None:
        return True
    if a is None or b is None:
        return False
    if isinstance(a, bool) or isinstance(b, bool):
        return bool(a) == bool(b)
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(float(a) - float(b)) <= float_tol
    return str(a).strip() == str(b).strip()


def _row_sort_key(row: list[Any]) -> tuple:
    parts = []
    for v in row:
        if v is None:
            parts.append((0, ""))
        elif isinstance(v, (int, float)):
            parts.append((1, f"{float(v):020.4f}"))
        else:
            parts.append((2, str(v)))
    return tuple(parts)


def grade_sql(
    user_sql: str,
    reference_sql: str,
    order_sensitive: bool = False,
    float_tol: float = 0.02,
    check_column_names: bool = True,
    required_patterns: list[tuple[str, str]] | None = None,
) -> dict[str, Any]:
    user_res = execute_sql(user_sql, max_rows=5000)
    if not user_res["ok"]:
        return {
            "passed": False,
            "feedback": f"SQL Error: {user_res['error']}",
            "expected_preview": None,
            "execution": user_res,
        }

    ref_res = execute_sql(reference_sql, max_rows=5000)
    if not ref_res["ok"]:
        return {
            "passed": False,
            "feedback": f"Internal reference query error: {ref_res['error']}",
            "expected_preview": None,
            "execution": user_res,
        }

    if required_patterns:
        cleaned_user = _strip_sql_comments(user_sql)
        for pattern, msg in required_patterns:
            if not re.search(pattern, cleaned_user, re.IGNORECASE):
                return {
                    "passed": False,
                    "feedback": f"Requirement check: {msg}",
                    "expected_preview": {
                        "columns": ref_res["columns"],
                        "rows": ref_res["rows"][:15],
                        "row_count": ref_res["row_count"],
                    },
                    "execution": _trim_execution(user_res),
                }

    u_cols = [c.lower() for c in user_res["columns"]]
    r_cols = [c.lower() for c in ref_res["columns"]]
    if len(u_cols) != len(r_cols):
        return {
            "passed": False,
            "feedback": (
                f"Column count mismatch: got {len(u_cols)} columns ({user_res['columns']}), "
                f"expected {len(r_cols)} columns ({ref_res['columns']})."
            ),
            "expected_preview": {
                "columns": ref_res["columns"],
                "rows": ref_res["rows"][:15],
                "row_count": ref_res["row_count"],
            },
            "execution": _trim_execution(user_res),
        }

    if check_column_names and u_cols != r_cols:
        return {
            "passed": False,
            "feedback": (
                f"Column names mismatch: got {user_res['columns']}, "
                f"expected {ref_res['columns']}."
            ),
            "expected_preview": {
                "columns": ref_res["columns"],
                "rows": ref_res["rows"][:15],
                "row_count": ref_res["row_count"],
            },
            "execution": _trim_execution(user_res),
        }

    u_rows = user_res["_all_rows"]
    r_rows = ref_res["_all_rows"]
    if len(u_rows) != len(r_rows):
        return {
            "passed": False,
            "feedback": f"Row count mismatch: your query returned {len(u_rows)} rows, expected {len(r_rows)} rows.",
            "expected_preview": {
                "columns": ref_res["columns"],
                "rows": ref_res["rows"][:15],
                "row_count": ref_res["row_count"],
            },
            "execution": _trim_execution(user_res),
        }

    if not order_sensitive:
        u_cmp = sorted(u_rows, key=_row_sort_key)
        r_cmp = sorted(r_rows, key=_row_sort_key)
    else:
        u_cmp = u_rows
        r_cmp = r_rows

    for idx, (ur, rr) in enumerate(zip(u_cmp, r_cmp), start=1):
        if not all(_cells_equal(uc, rc, float_tol=float_tol) for uc, rc in zip(ur, rr)):
            return {
                "passed": False,
                "feedback": (
                    f"Value mismatch at {'sorted ' if not order_sensitive else ''}row {idx}: "
                    f"got {ur}, expected {rr}."
                ),
                "expected_preview": {
                    "columns": ref_res["columns"],
                    "rows": ref_res["rows"][:15],
                    "row_count": ref_res["row_count"],
                },
                "execution": _trim_execution(user_res),
            }

    return {
        "passed": True,
        "feedback": f"All {len(r_rows)} rows and {len(r_cols)} columns match exactly!",
        "expected_preview": None,
        "execution": _trim_execution(user_res),
    }


def _trim_execution(res: dict[str, Any], limit: int = 200) -> dict[str, Any]:
    out = dict(res)
    out.pop("_all_rows", None)
    out["rows"] = out["rows"][:limit]
    out["truncated"] = out["row_count"] > limit
    return out


def get_schema_info() -> dict[str, Any]:
    ensure_data_ready()
    con = duckdb.connect(str(DUCKDB_PATH), read_only=True)
    tables_meta: list[dict[str, Any]] = []
    try:
        table_names = [r[0] for r in con.execute("SHOW TABLES").fetchall()]
        for tname in table_names:
            desc = con.execute(f"DESCRIBE {tname}").fetchall()
            count = con.execute(f"SELECT COUNT(*) FROM {tname}").fetchone()[0]
            sample_rel = con.execute(f"SELECT * FROM {tname} LIMIT 5")
            sample_cols = [d[0] for d in sample_rel.description]
            sample_rows = [
                [_normalize_cell(c) for c in r]
                for r in sample_rel.fetchall()
            ]
            tables_meta.append(
                {
                    "name": tname,
                    "row_count": count,
                    "columns": [{"name": row[0], "type": row[1]} for row in desc],
                    "sample_columns": sample_cols,
                    "sample_rows": sample_rows,
                }
            )
    finally:
        con.close()

    relationships = [
        {"from": "dim_date.full_date", "to": "fact_orders.order_date", "cardinality": "1 : *"},
        {"from": "dim_customers.customer_id", "to": "fact_orders.customer_id", "cardinality": "1 : *"},
        {"from": "fact_orders.order_id", "to": "fact_order_items.order_id", "cardinality": "1 : *"},
        {"from": "fact_orders.order_id", "to": "fact_returns.order_id", "cardinality": "1 : *"},
        {"from": "dim_products.product_id", "to": "fact_order_items.product_id", "cardinality": "1 : *"},
    ]
    return {"tables": tables_meta, "relationships": relationships}
