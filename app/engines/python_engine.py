"""Sandboxed Pandas & NumPy execution and auto-grading engine."""

from __future__ import annotations

import builtins
import collections
import contextlib
import datetime
import io
import itertools
import math
import re
import time
from typing import Any

import numpy as np
import pandas as pd

from app.data_generator import ensure_data_ready

ALLOWED_MODULES = {
    "pandas": pd,
    "pd": pd,
    "numpy": np,
    "np": np,
    "math": math,
    "datetime": datetime,
    "re": re,
    "collections": collections,
    "itertools": itertools,
}

SAFE_BUILTIN_NAMES = [
    "abs", "all", "any", "bool", "dict", "divmod", "enumerate", "filter",
    "float", "frozenset", "int", "isinstance", "len", "list", "map", "max",
    "min", "pow", "print", "range", "reversed", "round", "set", "slice",
    "sorted", "str", "sum", "tuple", "type", "zip",
    "ValueError", "KeyError", "TypeError", "IndexError", "ZeroDivisionError",
]

_BASE_DFS_CACHE: dict[str, pd.DataFrame] | None = None


def _get_base_dfs() -> dict[str, pd.DataFrame]:
    global _BASE_DFS_CACHE
    if _BASE_DFS_CACHE is None:
        raw = ensure_data_ready()
        # Parse standard date columns as datetime64[ns] or keep ISO strings?
        # Keep string dates as-is in CSVs? Wait: in pandas analytics, having order_date & signup_date
        # as strings initially OR datetime? Keeping them as loaded from CSV (strings) mirrors real CSVs
        # AND lets date-parsing drills test pd.to_datetime() realistically, OR we can keep standard tables
        # clean and raw_orders_messy messy. Let's check: keeping CSV strings means students who want
        # .dt.year learn pd.to_datetime() cleanly, or we can clarify in every prompt!
        _BASE_DFS_CACHE = raw
    return _BASE_DFS_CACHE


def _safe_import(name: str, globals=None, locals=None, fromlist=(), level=0):
    root_name = name.split(".")[0]
    if root_name in ALLOWED_MODULES:
        return ALLOWED_MODULES[root_name]
    raise ImportError(f"Module '{name}' is not permitted in the analytics sandbox.")


def _make_safe_builtins() -> dict[str, Any]:
    safe = {name: getattr(builtins, name) for name in SAFE_BUILTIN_NAMES}
    safe["__import__"] = _safe_import
    return safe


def _normalize_scalar(val: Any) -> Any:
    if val is None:
        return None
    try:
        if pd.isna(val):
            return None
    except Exception:
        pass
    if isinstance(val, (np.integer,)):
        return int(val)
    if isinstance(val, (np.floating, float)):
        f = float(val)
        if math.isnan(f) or math.isinf(f):
            return None
        return round(f, 6)
    if isinstance(val, (np.bool_, bool)):
        return bool(val)
    if isinstance(val, (pd.Timestamp, datetime.datetime, datetime.date)):
        return str(val)[:10]
    return val


def _result_to_preview(result: Any, max_rows: int = 100) -> dict[str, Any]:
    if result is None:
        return {"kind": "none", "columns": [], "rows": [], "row_count": 0, "scalar": None}
    if isinstance(result, pd.DataFrame):
        df_disp = result.head(max_rows).copy()
        columns = [str(c) for c in df_disp.columns]
        rows = [[_normalize_scalar(v) for v in row] for row in df_disp.itertuples(index=False, name=None)]
        return {
            "kind": "dataframe",
            "columns": columns,
            "rows": rows,
            "row_count": len(result),
            "truncated": len(result) > max_rows,
            "scalar": None,
        }
    if isinstance(result, pd.Series):
        df_s = result.reset_index()
        return _result_to_preview(df_s, max_rows=max_rows)
    if isinstance(result, (list, tuple)):
        return {
            "kind": "list",
            "columns": ["value"],
            "rows": [[_normalize_scalar(v)] for v in result[:max_rows]],
            "row_count": len(result),
            "truncated": len(result) > max_rows,
            "scalar": None,
        }
    if isinstance(result, dict):
        items = list(result.items())
        return {
            "kind": "dict",
            "columns": ["key", "value"],
            "rows": [[str(k), _normalize_scalar(v)] for k, v in items[:max_rows]],
            "row_count": len(items),
            "truncated": len(items) > max_rows,
            "scalar": None,
        }
    return {
        "kind": "scalar",
        "columns": ["result"],
        "rows": [[_normalize_scalar(result)]],
        "row_count": 1,
        "truncated": False,
        "scalar": _normalize_scalar(result),
    }


def execute_python(code: str, max_rows: int = 150) -> dict[str, Any]:
    if not code or not code.strip():
        return {
            "ok": False,
            "error": "Code is empty. Assign your final output to `result`.",
            "stdout": "",
            "preview": _result_to_preview(None),
            "execution_ms": 0.0,
        }

    # Block dunder attribute escapes
    if re.search(r"__(class|bases|subclasses|globals|builtins|code|import)__", code):
        return {
            "ok": False,
            "error": "Restricted sandbox: dunder introspection attributes are not allowed.",
            "stdout": "",
            "preview": _result_to_preview(None),
            "execution_ms": 0.0,
        }

    dfs = _get_base_dfs()
    namespace: dict[str, Any] = {
        "__builtins__": _make_safe_builtins(),
        "pd": pd,
        "np": np,
        "math": math,
        "re": re,
        "datetime": datetime,
        # Primary friendly names
        "orders": dfs["fact_orders"].copy(),
        "order_items": dfs["fact_order_items"].copy(),
        "customers": dfs["dim_customers"].copy(),
        "products": dfs["dim_products"].copy(),
        "returns": dfs["fact_returns"].copy(),
        "dim_date": dfs["dim_date"].copy(),
        "raw_orders_messy": dfs["raw_orders_messy"].copy(),
        # Star-schema aliases
        "fact_orders": dfs["fact_orders"].copy(),
        "fact_order_items": dfs["fact_order_items"].copy(),
        "dim_customers": dfs["dim_customers"].copy(),
        "dim_products": dfs["dim_products"].copy(),
        "fact_returns": dfs["fact_returns"].copy(),
    }

    buf = io.StringIO()
    t0 = time.perf_counter()
    try:
        with contextlib.redirect_stdout(buf):
            exec(compile(code, "<analytics_drill>", "exec"), namespace, namespace)
        elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
        result_obj = namespace.get("result", None)
        return {
            "ok": True,
            "error": None,
            "stdout": buf.getvalue()[:4000],
            "preview": _result_to_preview(result_obj, max_rows=max_rows),
            "_raw_result": result_obj,
            "execution_ms": elapsed_ms,
        }
    except Exception as exc:
        elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
        return {
            "ok": False,
            "error": f"{type(exc).__name__}: {exc}",
            "stdout": buf.getvalue()[:4000],
            "preview": _result_to_preview(None),
            "_raw_result": None,
            "execution_ms": elapsed_ms,
        }


def _to_comparable_df(obj: Any) -> pd.DataFrame | None:
    if isinstance(obj, pd.DataFrame):
        return obj.reset_index(drop=True) if not isinstance(obj.index, pd.RangeIndex) or obj.index.start != 0 else obj.copy()
    if isinstance(obj, pd.Series):
        return obj.reset_index()
    return None


def _values_equal(a: Any, b: Any, float_tol: float = 0.02) -> bool:
    na = _normalize_scalar(a)
    nb = _normalize_scalar(b)
    if na is None and nb is None:
        return True
    if na is None or nb is None:
        return False
    if isinstance(na, bool) or isinstance(nb, bool):
        return bool(na) == bool(nb)
    if isinstance(na, (int, float)) and isinstance(nb, (int, float)):
        return abs(float(na) - float(nb)) <= float_tol
    return str(na).strip() == str(nb).strip()


def _trim_py_exec(res: dict[str, Any]) -> dict[str, Any]:
    out = dict(res)
    out.pop("_raw_result", None)
    return out


def grade_python(
    user_code: str,
    reference_code: str,
    order_sensitive: bool = False,
    float_tol: float = 0.02,
    check_columns: bool = True,
    forbid_patterns: list[tuple[str, str]] | None = None,
    required_patterns: list[tuple[str, str]] | None = None,
) -> dict[str, Any]:
    user_res = execute_python(user_code, max_rows=150)
    if not user_res["ok"]:
        return {
            "passed": False,
            "feedback": f"Python Error: {user_res['error']}",
            "expected_preview": None,
            "execution": _trim_py_exec(user_res),
        }

    if forbid_patterns:
        for pat, msg in forbid_patterns:
            if re.search(pat, user_code):
                return {
                    "passed": False,
                    "feedback": f"Style / Performance Rule: {msg}",
                    "expected_preview": None,
                    "execution": _trim_py_exec(user_res),
                }

    if required_patterns:
        for pat, msg in required_patterns:
            if not re.search(pat, user_code):
                return {
                    "passed": False,
                    "feedback": f"Requirement check: {msg}",
                    "expected_preview": None,
                    "execution": _trim_py_exec(user_res),
                }

    ref_res = execute_python(reference_code, max_rows=20)
    if not ref_res["ok"]:
        return {
            "passed": False,
            "feedback": f"Internal reference solution error: {ref_res['error']}",
            "expected_preview": None,
            "execution": _trim_py_exec(user_res),
        }

    u_val = user_res["_raw_result"]
    r_val = ref_res["_raw_result"]
    if u_val is None:
        return {
            "passed": False,
            "feedback": "Your code ran without errors, but `result` is None or not assigned. Assign your final output to `result`.",
            "expected_preview": ref_res["preview"],
            "execution": _trim_py_exec(user_res),
        }

    u_df = _to_comparable_df(u_val)
    r_df = _to_comparable_df(r_val)

    if r_df is not None:
        if u_df is None:
            return {
                "passed": False,
                "feedback": f"Expected `result` to be a DataFrame (or Series), got {type(u_val).__name__}.",
                "expected_preview": ref_res["preview"],
                "execution": _trim_py_exec(user_res),
            }

        if len(u_df.columns) != len(r_df.columns):
            return {
                "passed": False,
                "feedback": (
                    f"Column count mismatch: got {len(u_df.columns)} columns ({list(u_df.columns)}), "
                    f"expected {len(r_df.columns)} columns ({list(r_df.columns)})."
                ),
                "expected_preview": ref_res["preview"],
                "execution": _trim_py_exec(user_res),
            }

        if check_columns:
            u_cols = [str(c) for c in u_df.columns]
            r_cols = [str(c) for c in r_df.columns]
            if u_cols != r_cols:
                # If column sets match but order differs, align user columns
                if set(u_cols) == set(r_cols):
                    u_df = u_df[r_df.columns]
                else:
                    return {
                        "passed": False,
                        "feedback": f"Column names mismatch: got {u_cols}, expected {r_cols}.",
                        "expected_preview": ref_res["preview"],
                        "execution": _trim_py_exec(user_res),
                    }

        if len(u_df) != len(r_df):
            return {
                "passed": False,
                "feedback": f"Row count mismatch: got {len(u_df)} rows, expected {len(r_df)} rows.",
                "expected_preview": ref_res["preview"],
                "execution": _trim_py_exec(user_res),
            }

        u_rows = [[_normalize_scalar(v) for v in row] for row in u_df.itertuples(index=False, name=None)]
        r_rows = [[_normalize_scalar(v) for v in row] for row in r_df.itertuples(index=False, name=None)]

        if not order_sensitive:
            def _key(row):
                return tuple((0, "") if v is None else ((1, f"{float(v):020.4f}") if isinstance(v, (int, float)) else (2, str(v))) for v in row)
            u_rows = sorted(u_rows, key=_key)
            r_rows = sorted(r_rows, key=_key)

        for idx, (ur, rr) in enumerate(zip(u_rows, r_rows), start=1):
            if not all(_values_equal(uc, rc, float_tol=float_tol) for uc, rc in zip(ur, rr)):
                return {
                    "passed": False,
                    "feedback": f"Value mismatch at row {idx}: got {ur}, expected {rr}.",
                    "expected_preview": ref_res["preview"],
                    "execution": _trim_py_exec(user_res),
                }

        return {
            "passed": True,
            "feedback": f"Passed! Output matches all {len(r_df)} rows and {len(r_df.columns)} columns.",
            "expected_preview": None,
            "execution": _trim_py_exec(user_res),
        }

    # Scalar / dict / list comparison
    if isinstance(r_val, dict):
        if not isinstance(u_val, dict) or set(u_val.keys()) != set(r_val.keys()):
            return {
                "passed": False,
                "feedback": f"Dictionary keys mismatch: got {u_val}, expected keys {list(r_val.keys())}.",
                "expected_preview": ref_res["preview"],
                "execution": _trim_py_exec(user_res),
            }
        for k in r_val:
            if not _values_equal(u_val[k], r_val[k], float_tol=float_tol):
                return {
                    "passed": False,
                    "feedback": f"Value mismatch for key '{k}': got {u_val[k]}, expected {r_val[k]}.",
                    "expected_preview": ref_res["preview"],
                    "execution": _trim_py_exec(user_res),
                }
        return {
            "passed": True,
            "feedback": "Passed! Dictionary result matches.",
            "expected_preview": None,
            "execution": _trim_py_exec(user_res),
        }

    if _values_equal(u_val, r_val, float_tol=float_tol):
        return {
            "passed": True,
            "feedback": f"Passed! Result equals {_normalize_scalar(r_val)}.",
            "expected_preview": None,
            "execution": _trim_py_exec(user_res),
        }

    return {
        "passed": False,
        "feedback": f"Result mismatch: got {_normalize_scalar(u_val)}, expected {_normalize_scalar(r_val)}.",
        "expected_preview": ref_res["preview"],
        "execution": _trim_py_exec(user_res),
    }
