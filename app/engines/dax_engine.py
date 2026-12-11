"""Genuine Star-Schema DAX Parser, Filter-Context & Time-Intelligence Engine."""

from __future__ import annotations

import math
import re
from typing import Any

import numpy as np
import pandas as pd

from app.data_generator import ensure_data_ready

# Star-schema table names and canonical lowercase aliases
TABLE_ALIASES = {
    "dim_date": "dim_date",
    "dates": "dim_date",
    "dim_customers": "dim_customers",
    "customers": "dim_customers",
    "dim_products": "dim_products",
    "products": "dim_products",
    "fact_orders": "fact_orders",
    "orders": "fact_orders",
    "fact_order_items": "fact_order_items",
    "order_items": "fact_order_items",
    "fact_returns": "fact_returns",
    "returns": "fact_returns",
}

_TABLES_CACHE: dict[str, pd.DataFrame] | None = None


def _get_tables() -> dict[str, pd.DataFrame]:
    global _TABLES_CACHE
    if _TABLES_CACHE is None:
        raw = ensure_data_ready()
        _TABLES_CACHE = {
            "dim_date": raw["dim_date"].copy(),
            "dim_customers": raw["dim_customers"].copy(),
            "dim_products": raw["dim_products"].copy(),
            "fact_orders": raw["fact_orders"].copy(),
            "fact_order_items": raw["fact_order_items"].copy(),
            "fact_returns": raw["fact_returns"].copy(),
        }
        # Precompute parsed datetime for time intelligence
        _TABLES_CACHE["dim_date"]["_dt"] = pd.to_datetime(_TABLES_CACHE["dim_date"]["full_date"])
        _TABLES_CACHE["fact_orders"]["_dt"] = pd.to_datetime(_TABLES_CACHE["fact_orders"]["order_date"])
    return _TABLES_CACHE


def resolve_table_name(name: str) -> str:
    clean = name.strip().strip("'").lower()
    if clean not in TABLE_ALIASES:
        raise ValueError(f"Unknown table '{name}' in DAX expression.")
    return TABLE_ALIASES[clean]


def parse_col_ref(token: str) -> tuple[str, str]:
    m = re.fullmatch(r"('?[\w ]+'?)\[([\w ]+)\]", token.strip())
    if not m:
        raise ValueError(f"Invalid column reference '{token}'. Expected Table[Column].")
    return resolve_table_name(m.group(1)), m.group(2).strip()


# Predefined core base measures so formulas referencing [Gross Revenue] etc. work if needed
CORE_MEASURES: dict[str, str] = {
    "gross revenue": "SUM(fact_order_items[line_revenue])",
    "total revenue": "SUM(fact_order_items[line_revenue])",
    "completed revenue": 'CALCULATE(SUM(fact_order_items[line_revenue]), fact_orders[status] = "Completed")',
    "total cost": "SUM(fact_order_items[line_cost])",
    "total quantity": "SUM(fact_order_items[quantity])",
    "order count": "DISTINCTCOUNT(fact_orders[order_id])",
}


class DaxToken:
    def __init__(self, kind: str, value: Any):
        self.kind = kind
        self.value = value


def _strip_dax_comments(code: str) -> str:
    code = re.sub(r"/\*.*?\*/", " ", code, flags=re.DOTALL)
    lines = []
    for line in code.splitlines():
        # Strip -- or // outside quotes
        out = []
        in_q = False
        i = 0
        while i < len(line):
            if line[i] == '"':
                in_q = not in_q
                out.append(line[i])
                i += 1
            elif not in_q and line[i:i + 2] in ("--", "//"):
                break
            else:
                out.append(line[i])
                i += 1
        lines.append("".join(out))
    return "\n".join(lines).strip()


def _strip_measure_header(code: str) -> str:
    """Allow optional `Measure Name = <expr>` or `Measure Name := <expr>` prefix."""
    m = re.match(r"^\s*\[?([A-Za-z0-9_ %/$()-]+?)\]?\s*:?=\s*(.+)$", code, flags=re.DOTALL)
    if m:
        lhs = m.group(1).strip()
        # Ensure LHS isn't a DAX keyword or function call
        if "(" not in lhs and not lhs.upper().startswith(("VAR ", "RETURN ", "CALCULATE", "SUM", "IF")):
            return m.group(2).strip()
    return code.strip()


def _tokenize_dax(expr: str) -> list[DaxToken]:
    tokens: list[DaxToken] = []
    i = 0
    n = len(expr)
    while i < n:
        ch = expr[i]
        if ch.isspace():
            i += 1
            continue
        if ch == '"':
            j = i + 1
            chars = []
            while j < n:
                if expr[j] == '"':
                    if j + 1 < n and expr[j + 1] == '"':
                        chars.append('"')
                        j += 2
                    else:
                        j += 1
                        break
                else:
                    chars.append(expr[j])
                    j += 1
            tokens.append(DaxToken("STRING", "".join(chars)))
            i = j
            continue
        if ch.isdigit() or (ch == "." and i + 1 < n and expr[i + 1].isdigit()):
            m = re.match(r"\d+(?:\.\d+)?", expr[i:])
            assert m is not None
            raw = m.group(0)
            tokens.append(DaxToken("NUMBER", float(raw) if "." in raw else int(raw)))
            i += len(raw)
            continue
        if expr[i:i + 2] in ("<>", "<=", ">=", "&&", "||"):
            tokens.append(DaxToken("OP", expr[i:i + 2]))
            i += 2
            continue
        if ch in "+-*/&=<>(),{}":
            kind_map = {
                "(": "LPAREN",
                ")": "RPAREN",
                ",": "COMMA",
                "{": "LBRACE",
                "}": "RBRACE",
            }
            tokens.append(DaxToken(kind_map.get(ch, "OP"), ch))
            i += 1
            continue
        # Measure reference [Measure Name]
        if ch == "[":
            j = expr.find("]", i + 1)
            if j == -1:
                raise ValueError("Unclosed '[' in DAX expression.")
            tokens.append(DaxToken("MEASUREREF", expr[i + 1:j].strip()))
            i = j + 1
            continue
        # Quoted table + column 'Table Name'[Column]
        if ch == "'":
            j = expr.find("'", i + 1)
            if j == -1:
                raise ValueError("Unclosed single quote in DAX table name.")
            tbl = expr[i + 1:j]
            k = j + 1
            if k < n and expr[k] == "[":
                m_end = expr.find("]", k + 1)
                if m_end == -1:
                    raise ValueError("Unclosed column bracket.")
                col = expr[k + 1:m_end]
                tokens.append(DaxToken("COLREF", f"{tbl}[{col}]"))
                i = m_end + 1
            else:
                tokens.append(DaxToken("IDENT", tbl))
                i = j + 1
            continue
        # Identifier or Table[Col]
        m = re.match(r"[A-Za-z_][A-Za-z0-9_.]*", expr[i:])
        if m:
            word = m.group(0)
            i += len(word)
            if i < n and expr[i] == "[":
                m_end = expr.find("]", i + 1)
                if m_end == -1:
                    raise ValueError("Unclosed '[' in column reference.")
                col = expr[i + 1:m_end]
                tokens.append(DaxToken("COLREF", f"{word}[{col}]"))
                i = m_end + 1
                continue
            upper = word.upper()
            if upper == "TRUE":
                tokens.append(DaxToken("BOOL", True))
            elif upper == "FALSE":
                tokens.append(DaxToken("BOOL", False))
            elif upper in ("VAR", "RETURN", "IN", "NOT"):
                tokens.append(DaxToken(upper, upper))
            else:
                tokens.append(DaxToken("IDENT", word))
            continue
        raise ValueError(f"Unexpected character '{ch}' in DAX expression.")
    tokens.append(DaxToken("EOF", None))
    return tokens


# AST Node classes
class ASTNode:
    pass


class LiteralNode(ASTNode):
    def __init__(self, val: Any):
        self.val = val


class IdentNode(ASTNode):
    def __init__(self, name: str):
        self.name = name


class ColRefNode(ASTNode):
    def __init__(self, table: str, col: str):
        self.table = table
        self.col = col


class MeasureRefNode(ASTNode):
    def __init__(self, name: str):
        self.name = name


class BinOpNode(ASTNode):
    def __init__(self, op: str, left: ASTNode, right: ASTNode):
        self.op = op
        self.left = left
        self.right = right


class UnaryOpNode(ASTNode):
    def __init__(self, op: str, operand: ASTNode):
        self.op = op
        self.operand = operand


class InListNode(ASTNode):
    def __init__(self, expr: ASTNode, items: list[ASTNode]):
        self.expr = expr
        self.items = items


class CallNode(ASTNode):
    def __init__(self, name: str, args: list[ASTNode]):
        self.name = name.upper()
        self.args = args


class VarBlockNode(ASTNode):
    def __init__(self, bindings: list[tuple[str, ASTNode]], ret: ASTNode):
        self.bindings = bindings
        self.ret = ret


class _DaxParser:
    def __init__(self, tokens: list[DaxToken]):
        self.tokens = tokens
        self.pos = 0

    def peek(self, offset: int = 0) -> DaxToken:
        idx = self.pos + offset
        return self.tokens[idx] if idx < len(self.tokens) else self.tokens[-1]

    def consume(self) -> DaxToken:
        t = self.tokens[self.pos]
        self.pos += 1
        return t

    def parse(self) -> ASTNode:
        node = self.parse_var_or_expr()
        if self.peek().kind != "EOF":
            raise ValueError(f"Unexpected token '{self.peek().value}' in DAX formula.")
        return node

    def parse_var_or_expr(self) -> ASTNode:
        if self.peek().kind == "VAR":
            bindings: list[tuple[str, ASTNode]] = []
            while self.peek().kind == "VAR":
                self.consume()
                var_tok = self.consume()
                if var_tok.kind != "IDENT":
                    raise ValueError("Expected variable name after VAR.")
                if self.peek().kind != "OP" or self.peek().value != "=":
                    raise ValueError(f"Expected '=' after VAR {var_tok.value}.")
                self.consume()
                val_node = self.parse_expr()
                bindings.append((var_tok.value.lower(), val_node))
            if self.peek().kind != "RETURN":
                raise ValueError("Expected RETURN after VAR declarations.")
            self.consume()
            ret_node = self.parse_var_or_expr()
            return VarBlockNode(bindings, ret_node)
        return self.parse_expr()

    def parse_expr(self) -> ASTNode:
        return self.parse_or()

    def parse_or(self) -> ASTNode:
        left = self.parse_and()
        while self.peek().kind == "OP" and self.peek().value == "||":
            self.consume()
            right = self.parse_and()
            left = BinOpNode("||", left, right)
        return left

    def parse_and(self) -> ASTNode:
        left = self.parse_not()
        while self.peek().kind == "OP" and self.peek().value == "&&":
            self.consume()
            right = self.parse_not()
            left = BinOpNode("&&", left, right)
        return left

    def parse_not(self) -> ASTNode:
        if self.peek().kind == "NOT" and self.peek(1).kind != "LPAREN":
            self.consume()
            return UnaryOpNode("NOT", self.parse_not())
        return self.parse_compare()

    def parse_compare(self) -> ASTNode:
        left = self.parse_concat()
        if self.peek().kind == "IN":
            self.consume()
            if self.peek().kind != "LBRACE":
                raise ValueError("Expected '{' after IN.")
            self.consume()
            items = []
            while self.peek().kind != "RBRACE":
                items.append(self.parse_expr())
                if self.peek().kind == "COMMA":
                    self.consume()
                elif self.peek().kind != "RBRACE":
                    raise ValueError("Expected ',' or '}' in IN list.")
            self.consume()
            return InListNode(left, items)
        while self.peek().kind == "OP" and self.peek().value in ("=", "<>", "<", "<=", ">", ">="):
            op = self.consume().value
            right = self.parse_concat()
            left = BinOpNode(op, left, right)
        return left

    def parse_concat(self) -> ASTNode:
        left = self.parse_add()
        while self.peek().kind == "OP" and self.peek().value == "&":
            self.consume()
            right = self.parse_add()
            left = BinOpNode("&", left, right)
        return left

    def parse_add(self) -> ASTNode:
        left = self.parse_mul()
        while self.peek().kind == "OP" and self.peek().value in ("+", "-"):
            op = self.consume().value
            right = self.parse_mul()
            left = BinOpNode(op, left, right)
        return left

    def parse_mul(self) -> ASTNode:
        left = self.parse_unary()
        while self.peek().kind == "OP" and self.peek().value in ("*", "/"):
            op = self.consume().value
            right = self.parse_unary()
            left = BinOpNode(op, left, right)
        return left

    def parse_unary(self) -> ASTNode:
        if self.peek().kind == "OP" and self.peek().value in ("+", "-"):
            op = self.consume().value
            return UnaryOpNode(op, self.parse_unary())
        return self.parse_primary()

    def parse_primary(self) -> ASTNode:
        tok = self.peek()
        if tok.kind in ("NUMBER", "STRING", "BOOL"):
            self.consume()
            return LiteralNode(tok.value)
        if tok.kind == "LPAREN":
            self.consume()
            node = self.parse_var_or_expr()
            if self.peek().kind != "RPAREN":
                raise ValueError("Missing closing ')' in DAX expression.")
            self.consume()
            return node
        if tok.kind == "COLREF":
            self.consume()
            tbl, col = parse_col_ref(tok.value)
            return ColRefNode(tbl, col)
        if tok.kind == "MEASUREREF":
            self.consume()
            return MeasureRefNode(tok.value)
        if tok.kind in ("IDENT", "NOT"):
            name = self.consume().value
            if self.peek().kind == "LPAREN":
                self.consume()
                args: list[ASTNode] = []
                if self.peek().kind != "RPAREN":
                    while True:
                        args.append(self.parse_var_or_expr())
                        if self.peek().kind == "COMMA":
                            self.consume()
                        elif self.peek().kind == "RPAREN":
                            break
                        else:
                            raise ValueError(f"Expected ',' or ')' in call to {name}().")
                self.consume()
                return CallNode(name, args)
            return IdentNode(name)
        raise ValueError(f"Unexpected token '{tok.value}' ({tok.kind}) in DAX expression.")


def parse_dax(formula: str) -> ASTNode:
    cleaned = _strip_dax_comments(formula)
    expr_str = _strip_measure_header(cleaned)
    if not expr_str:
        raise ValueError("DAX formula is empty.")
    tokens = _tokenize_dax(expr_str)
    return _DaxParser(tokens).parse()


class FilterContext:
    """Represents active column filters, slicer context, and active row contexts."""

    def __init__(
        self,
        col_filters: dict[tuple[str, str], set[Any]] | None = None,
        slicer_filters: dict[tuple[str, str], set[Any]] | None = None,
        table_filters: dict[str, set[int]] | None = None,
        vars_env: dict[str, Any] | None = None,
        row_stack: list[tuple[str, dict[str, Any]]] | None = None,
    ):
        self.col_filters = {k: set(v) for k, v in (col_filters or {}).items()}
        self.slicer_filters = {k: set(v) for k, v in (slicer_filters or {}).items()}
        self.table_filters = {k: set(v) for k, v in (table_filters or {}).items()}
        self.vars_env = dict(vars_env or {})
        self.row_stack = list(row_stack or [])

    def clone(self) -> "FilterContext":
        return FilterContext(
            col_filters=self.col_filters,
            slicer_filters=self.slicer_filters,
            table_filters=self.table_filters,
            vars_env=self.vars_env,
            row_stack=self.row_stack,
        )


def _get_filtered_tables(ctx: FilterContext) -> dict[str, pd.DataFrame]:
    """Apply column filters + star-schema 1->* relationship propagation."""
    base = _get_tables()
    filtered: dict[str, pd.DataFrame] = {}

    for tname, df in base.items():
        mask = pd.Series(True, index=df.index)
        for (ftbl, fcol), allowed in ctx.col_filters.items():
            if ftbl == tname:
                if fcol not in df.columns:
                    raise ValueError(f"Column '{fcol}' does not exist in table '{tname}'.")
                mask &= df[fcol].isin(allowed)
        if tname in ctx.table_filters:
            mask &= df.index.isin(ctx.table_filters[tname])
        filtered[tname] = df[mask]

    # Propagate 1 -> * along NovaCart star schema:
    # 1. dim_date & dim_customers -> fact_orders
    orders_df = filtered["fact_orders"]
    if len(filtered["dim_date"]) < len(base["dim_date"]):
        orders_df = orders_df[orders_df["order_date"].isin(filtered["dim_date"]["full_date"])]
    if len(filtered["dim_customers"]) < len(base["dim_customers"]):
        orders_df = orders_df[orders_df["customer_id"].isin(filtered["dim_customers"]["customer_id"])]
    filtered["fact_orders"] = orders_df

    # 2. fact_orders & dim_products -> fact_order_items
    items_df = filtered["fact_order_items"]
    if len(orders_df) < len(base["fact_orders"]):
        items_df = items_df[items_df["order_id"].isin(orders_df["order_id"])]
    if len(filtered["dim_products"]) < len(base["dim_products"]):
        items_df = items_df[items_df["product_id"].isin(filtered["dim_products"]["product_id"])]
    filtered["fact_order_items"] = items_df

    # 3. fact_orders -> fact_returns
    ret_df = filtered["fact_returns"]
    if len(orders_df) < len(base["fact_orders"]):
        ret_df = ret_df[ret_df["order_id"].isin(orders_df["order_id"])]
    filtered["fact_returns"] = ret_df

    return filtered


def _lookup_related(row_table: str, row_data: dict[str, Any], target_table: str, target_col: str) -> Any:
    """Resolve RELATED(target_table[target_col]) from a row in row_table."""
    base = _get_tables()
    if row_table == target_table:
        return row_data.get(target_col)
    if row_table == "fact_order_items":
        if target_table == "dim_products":
            m = base["dim_products"]
            hit = m[m["product_id"] == row_data["product_id"]]
            return hit.iloc[0][target_col] if len(hit) else None
        if target_table in ("fact_orders", "dim_customers", "dim_date"):
            ord_df = base["fact_orders"]
            ord_hit = ord_df[ord_df["order_id"] == row_data["order_id"]]
            if not len(ord_hit):
                return None
            ord_row = ord_hit.iloc[0].to_dict()
            if target_table == "fact_orders":
                return ord_row.get(target_col)
            return _lookup_related("fact_orders", ord_row, target_table, target_col)
    if row_table == "fact_orders":
        if target_table == "dim_customers":
            c = base["dim_customers"]
            hit = c[c["customer_id"] == row_data["customer_id"]]
            return hit.iloc[0][target_col] if len(hit) else None
        if target_table == "dim_date":
            d = base["dim_date"]
            hit = d[d["full_date"] == row_data["order_date"]]
            return hit.iloc[0][target_col] if len(hit) else None
    if row_table == "fact_returns":
        ord_df = base["fact_orders"]
        ord_hit = ord_df[ord_df["order_id"] == row_data["order_id"]]
        if not len(ord_hit):
            return None
        return _lookup_related("fact_orders", ord_hit.iloc[0].to_dict(), target_table, target_col)
    raise ValueError(f"No many-to-one relationship path from '{row_table}' to '{target_table}'.")


def _dax_is_blank(val: Any) -> bool:
    if val is None:
        return True
    if isinstance(val, float) and (math.isnan(val) or math.isinf(val)):
        return True
    try:
        return bool(pd.isna(val))
    except Exception:
        return False


def _to_num_or_zero(val: Any) -> float:
    if _dax_is_blank(val):
        return 0.0
    if isinstance(val, bool):
        return 1.0 if val else 0.0
    return float(val)


def _compare_dax(a: Any, b: Any, op: str) -> bool:
    if _dax_is_blank(a):
        a = "" if isinstance(b, str) else 0
    if _dax_is_blank(b):
        b = "" if isinstance(a, str) else 0
    if isinstance(a, (int, float, np.number)) and isinstance(b, (int, float, np.number)) and not isinstance(a, bool) and not isinstance(b, bool):
        la, lb = float(a), float(b)
    elif isinstance(a, bool) and isinstance(b, bool):
        la, lb = a, b
    else:
        la, lb = str(a).lower(), str(b).lower()
    if op == "=":
        return la == lb
    if op == "<>":
        return la != lb
    if op == "<":
        return la < lb
    if op == "<=":
        return la <= lb
    if op == ">":
        return la > lb
    if op == ">=":
        return la >= lb
    return False


class DaxEvaluator:
    """Evaluates parsed DAX ASTs under a FilterContext."""

    def eval_scalar(self, node: ASTNode, ctx: FilterContext) -> Any:
        if isinstance(node, LiteralNode):
            return node.val

        if isinstance(node, IdentNode):
            key = node.name.lower()
            if key in ctx.vars_env:
                return ctx.vars_env[key]
            raise ValueError(f"Unknown identifier '{node.name}'.")

        if isinstance(node, ColRefNode):
            # Inside row context, look up the column directly on current row
            for r_tbl, r_data in reversed(ctx.row_stack):
                if r_tbl == node.table and node.col in r_data:
                    return r_data[node.col]
            raise ValueError(
                f"Cannot reference {node.table}[{node.col}] directly without an aggregation (SUM/MIN/MAX) or row context (SUMX/FILTER)."
            )

        if isinstance(node, MeasureRefNode):
            m_key = node.name.lower()
            if m_key not in CORE_MEASURES:
                raise ValueError(f"Unknown measure reference [{node.name}]. Write the full DAX expression inline.")
            # Context transition if inside row context!
            new_ctx = self._apply_context_transition(ctx)
            return self.eval_scalar(parse_dax(CORE_MEASURES[m_key]), new_ctx)

        if isinstance(node, VarBlockNode):
            local_ctx = ctx.clone()
            for vname, vexpr in node.bindings:
                val = self.eval_scalar(vexpr, local_ctx)
                local_ctx.vars_env[vname] = val
            return self.eval_scalar(node.ret, local_ctx)

        if isinstance(node, UnaryOpNode):
            val = self.eval_scalar(node.operand, ctx)
            if node.op == "-":
                return -_to_num_or_zero(val) if not _dax_is_blank(val) else None
            if node.op == "+":
                return _to_num_or_zero(val)
            if node.op == "NOT":
                return not bool(val)

        if isinstance(node, BinOpNode):
            if node.op == "&&":
                return bool(self.eval_scalar(node.left, ctx)) and bool(self.eval_scalar(node.right, ctx))
            if node.op == "||":
                return bool(self.eval_scalar(node.left, ctx)) or bool(self.eval_scalar(node.right, ctx))
            lval = self.eval_scalar(node.left, ctx)
            rval = self.eval_scalar(node.right, ctx)
            if node.op in ("=", "<>", "<", "<=", ">", ">="):
                return _compare_dax(lval, rval, node.op)
            if node.op == "&":
                return ("" if _dax_is_blank(lval) else str(lval)) + ("" if _dax_is_blank(rval) else str(rval))
            if node.op == "+":
                if _dax_is_blank(lval) and _dax_is_blank(rval):
                    return None
                return _to_num_or_zero(lval) + _to_num_or_zero(rval)
            if node.op == "-":
                if _dax_is_blank(lval) and _dax_is_blank(rval):
                    return None
                return _to_num_or_zero(lval) - _to_num_or_zero(rval)
            if node.op == "*":
                if _dax_is_blank(lval) or _dax_is_blank(rval):
                    return None
                return _to_num_or_zero(lval) * _to_num_or_zero(rval)
            if node.op == "/":
                if _dax_is_blank(lval):
                    return None
                den = _to_num_or_zero(rval)
                if den == 0:
                    return None
                return _to_num_or_zero(lval) / den

        if isinstance(node, InListNode):
            lhs = self.eval_scalar(node.expr, ctx)
            items = [self.eval_scalar(it, ctx) for it in node.items]
            return any(_compare_dax(lhs, it, "=") for it in items)

        if isinstance(node, CallNode):
            return self._eval_call(node, ctx)

        raise ValueError(f"Unsupported DAX node: {type(node).__name__}")

    def _apply_context_transition(self, ctx: FilterContext) -> FilterContext:
        """Convert active row context into equivalent column filters (used by CALCULATE & measures)."""
        new_ctx = ctx.clone()
        for r_tbl, r_data in ctx.row_stack:
            # Filter on primary key if available, else all scalar columns of row
            pk_map = {
                "dim_date": "full_date",
                "dim_customers": "customer_id",
                "dim_products": "product_id",
                "fact_orders": "order_id",
                "fact_order_items": "order_item_id",
                "fact_returns": "return_id",
            }
            pk = pk_map.get(r_tbl)
            if pk and pk in r_data:
                new_ctx.col_filters[(r_tbl, pk)] = {r_data[pk]}
            else:
                for col, val in r_data.items():
                    if not col.startswith("_"):
                        new_ctx.col_filters[(r_tbl, col)] = {val}
        new_ctx.row_stack = []
        return new_ctx

    def _eval_table_expr(self, node: ASTNode, ctx: FilterContext) -> tuple[str, pd.DataFrame]:
        base = _get_tables()
        if isinstance(node, IdentNode):
            tname = resolve_table_name(node.name)
            filtered = _get_filtered_tables(ctx)
            return tname, filtered[tname]
        if isinstance(node, CallNode):
            fn = node.name
            if fn in ("ALL", "REMOVEFILTERS"):
                if not node.args:
                    raise ValueError("ALL() without arguments cannot be used as a table iterator.")
                arg0 = node.args[0]
                if isinstance(arg0, IdentNode):
                    tname = resolve_table_name(arg0.name)
                    return tname, base[tname]
                if isinstance(arg0, ColRefNode):
                    tname, col = arg0.table, arg0.col
                    unique_df = base[tname][[col]].drop_duplicates().reset_index(drop=True)
                    return tname, unique_df
            if fn == "ALLSELECTED":
                slicer_only_ctx = FilterContext(col_filters=ctx.slicer_filters, slicer_filters=ctx.slicer_filters)
                filtered = _get_filtered_tables(slicer_only_ctx)
                arg0 = node.args[0]
                if isinstance(arg0, IdentNode):
                    tname = resolve_table_name(arg0.name)
                    return tname, filtered[tname]
                if isinstance(arg0, ColRefNode):
                    return arg0.table, filtered[arg0.table][[arg0.col]].drop_duplicates().reset_index(drop=True)
            if fn in ("VALUES", "DISTINCT"):
                arg0 = node.args[0]
                if isinstance(arg0, ColRefNode):
                    filtered = _get_filtered_tables(ctx)
                    return arg0.table, filtered[arg0.table][[arg0.col]].drop_duplicates().reset_index(drop=True)
                if isinstance(arg0, IdentNode):
                    tname = resolve_table_name(arg0.name)
                    return tname, _get_filtered_tables(ctx)[tname]
            if fn == "FILTER":
                if len(node.args) != 2:
                    raise ValueError("FILTER requires 2 arguments: FILTER(table, condition).")
                tname, df = self._eval_table_expr(node.args[0], ctx)
                keep_indices = []
                for idx, row in df.iterrows():
                    r_ctx = ctx.clone()
                    r_ctx.row_stack.append((tname, row.to_dict()))
                    if bool(self.eval_scalar(node.args[1], r_ctx)):
                        keep_indices.append(idx)
                return tname, df.loc[keep_indices]
        raise ValueError("Expected a valid table expression (table name, ALL(...), VALUES(...), or FILTER(...)).")

    def _apply_calculate_filter(self, fnode: ASTNode, outer_ctx: FilterContext, calc_ctx: FilterContext) -> None:
        base = _get_tables()
        # 1. ALL / REMOVEFILTERS
        if isinstance(fnode, CallNode) and fnode.name in ("ALL", "REMOVEFILTERS"):
            if not fnode.args:
                calc_ctx.col_filters.clear()
                calc_ctx.table_filters.clear()
                return
            for arg in fnode.args:
                if isinstance(arg, IdentNode):
                    tname = resolve_table_name(arg.name)
                    calc_ctx.col_filters = {k: v for k, v in calc_ctx.col_filters.items() if k[0] != tname}
                    calc_ctx.table_filters.pop(tname, None)
                elif isinstance(arg, ColRefNode):
                    calc_ctx.col_filters.pop((arg.table, arg.col), None)
            return

        # 2. ALLEXCEPT(table, col1, col2...)
        if isinstance(fnode, CallNode) and fnode.name == "ALLEXCEPT":
            tname = resolve_table_name(fnode.args[0].name if isinstance(fnode.args[0], IdentNode) else "")
            keep_cols = {(a.table, a.col) for a in fnode.args[1:] if isinstance(a, ColRefNode)}
            calc_ctx.col_filters = {
                k: v for k, v in calc_ctx.col_filters.items()
                if k[0] != tname or k in keep_cols
            }
            return

        # 3. ALLSELECTED
        if isinstance(fnode, CallNode) and fnode.name == "ALLSELECTED":
            if not fnode.args:
                calc_ctx.col_filters = {k: set(v) for k, v in outer_ctx.slicer_filters.items()}
                calc_ctx.table_filters.clear()
                return
            for arg in fnode.args:
                if isinstance(arg, IdentNode):
                    tname = resolve_table_name(arg.name)
                    calc_ctx.col_filters = {k: v for k, v in calc_ctx.col_filters.items() if k[0] != tname}
                    for k, v in outer_ctx.slicer_filters.items():
                        if k[0] == tname:
                            calc_ctx.col_filters[k] = set(v)
                elif isinstance(arg, ColRefNode):
                    key = (arg.table, arg.col)
                    if key in outer_ctx.slicer_filters:
                        calc_ctx.col_filters[key] = set(outer_ctx.slicer_filters[key])
                    else:
                        calc_ctx.col_filters.pop(key, None)
            return

        # 4. Time Intelligence Filters
        if isinstance(fnode, CallNode) and fnode.name in (
            "DATESYTD", "SAMEPERIODLASTYEAR", "PREVIOUSYEAR", "PREVIOUSMONTH", "DATEADD"
        ):
            filtered_outer = _get_filtered_tables(outer_ctx)
            active_dates = filtered_outer["dim_date"]
            if active_dates.empty:
                calc_ctx.col_filters[("dim_date", "full_date")] = set()
                return
            all_dates = base["dim_date"]
            cur_dts = active_dates["_dt"]
            max_dt = cur_dts.max()
            min_dt = cur_dts.min()

            if fnode.name == "DATESYTD":
                ytd_mask = (all_dates["year"] == max_dt.year) & (all_dates["_dt"] <= max_dt)
                target_dates = set(all_dates.loc[ytd_mask, "full_date"])
            elif fnode.name == "SAMEPERIODLASTYEAR":
                shifted = set((d - pd.DateOffset(years=1)).strftime("%Y-%m-%d") for d in cur_dts)
                target_dates = set(all_dates.loc[all_dates["full_date"].isin(shifted), "full_date"])
            elif fnode.name == "PREVIOUSYEAR":
                target_dates = set(all_dates.loc[all_dates["year"] == (min_dt.year - 1), "full_date"])
            elif fnode.name == "PREVIOUSMONTH":
                prev_m = (min_dt.replace(day=1) - pd.DateOffset(months=1))
                pm_mask = (all_dates["year"] == prev_m.year) & (all_dates["month"] == prev_m.month)
                target_dates = set(all_dates.loc[pm_mask, "full_date"])
            else:
                # DATEADD(dates, num, interval)
                num = int(self.eval_scalar(fnode.args[1], outer_ctx))
                interval = str(fnode.args[2].name if isinstance(fnode.args[2], IdentNode) else self.eval_scalar(fnode.args[2], outer_ctx)).upper()
                if interval == "YEAR":
                    shifted = set((d + pd.DateOffset(years=num)).strftime("%Y-%m-%d") for d in cur_dts)
                elif interval == "QUARTER":
                    shifted = set((d + pd.DateOffset(months=3 * num)).strftime("%Y-%m-%d") for d in cur_dts)
                elif interval == "MONTH":
                    shifted = set((d + pd.DateOffset(months=num)).strftime("%Y-%m-%d") for d in cur_dts)
                else:
                    shifted = set((d + pd.DateOffset(days=num)).strftime("%Y-%m-%d") for d in cur_dts)
                target_dates = set(all_dates.loc[all_dates["full_date"].isin(shifted), "full_date"])

            # Clear existing dim_date filters and apply computed date range
            calc_ctx.col_filters = {k: v for k, v in calc_ctx.col_filters.items() if k[0] != "dim_date"}
            calc_ctx.col_filters[("dim_date", "full_date")] = target_dates
            return

        # 5. KEEPFILTERS(inner)
        if isinstance(fnode, CallNode) and fnode.name == "KEEPFILTERS":
            inner_ctx = FilterContext()
            self._apply_calculate_filter(fnode.args[0], outer_ctx, inner_ctx)
            for k, allowed in inner_ctx.col_filters.items():
                if k in calc_ctx.col_filters:
                    calc_ctx.col_filters[k] = calc_ctx.col_filters[k].intersection(allowed)
                else:
                    calc_ctx.col_filters[k] = allowed
            return

        # 6. FILTER(...) as a CALCULATE filter argument
        if isinstance(fnode, CallNode) and fnode.name == "FILTER":
            tname, df = self._eval_table_expr(fnode, outer_ctx)
            idx_set = set(df.index.tolist())
            if tname in calc_ctx.table_filters:
                calc_ctx.table_filters[tname] &= idx_set
            else:
                calc_ctx.table_filters[tname] = idx_set
            return

        # 7. Boolean column predicate: Table[Col] = "Val" or Table[Col] IN {...} or compound &&
        if isinstance(fnode, BinOpNode) and fnode.op == "&&":
            self._apply_calculate_filter(fnode.left, outer_ctx, calc_ctx)
            self._apply_calculate_filter(fnode.right, outer_ctx, calc_ctx)
            return

        if isinstance(fnode, BinOpNode) and isinstance(fnode.left, ColRefNode):
            tname, col = fnode.left.table, fnode.left.col
            rhs = self.eval_scalar(fnode.right, outer_ctx)
            series = base[tname][col]
            allowed = {v for v in series.unique() if _compare_dax(v, rhs, fnode.op)}
            calc_ctx.col_filters[(tname, col)] = allowed
            return

        if isinstance(fnode, InListNode) and isinstance(fnode.expr, ColRefNode):
            tname, col = fnode.expr.table, fnode.expr.col
            items = [self.eval_scalar(it, outer_ctx) for it in fnode.items]
            series = base[tname][col]
            allowed = {v for v in series.unique() if any(_compare_dax(v, it, "=") for it in items)}
            calc_ctx.col_filters[(tname, col)] = allowed
            return

        raise ValueError("Unsupported filter argument inside CALCULATE.")

    def _eval_call(self, node: CallNode, ctx: FilterContext) -> Any:
        fn = node.name
        args = node.args

        if fn == "BLANK":
            return None
        if fn == "ISBLANK":
            return _dax_is_blank(self.eval_scalar(args[0], ctx))
        if fn == "COALESCE":
            for a in args:
                v = self.eval_scalar(a, ctx)
                if not _dax_is_blank(v):
                    return v
            return None
        if fn == "DIVIDE":
            num = self.eval_scalar(args[0], ctx)
            den = self.eval_scalar(args[1], ctx)
            alt = self.eval_scalar(args[2], ctx) if len(args) > 2 else None
            if _dax_is_blank(den) or float(den) == 0.0:
                return alt
            if _dax_is_blank(num):
                return 0.0 if alt is None else None
            return float(num) / float(den)
        if fn == "IF":
            cond = self.eval_scalar(args[0], ctx)
            if bool(cond):
                return self.eval_scalar(args[1], ctx)
            return self.eval_scalar(args[2], ctx) if len(args) > 2 else None
        if fn == "SWITCH":
            target = self.eval_scalar(args[0], ctx)
            i = 1
            while i + 1 < len(args):
                k = self.eval_scalar(args[i], ctx)
                if _compare_dax(target, k, "="):
                    return self.eval_scalar(args[i + 1], ctx)
                i += 2
            return self.eval_scalar(args[-1], ctx) if len(args) % 2 == 0 else None
        if fn == "AND":
            return bool(self.eval_scalar(args[0], ctx)) and bool(self.eval_scalar(args[1], ctx))
        if fn == "OR":
            return bool(self.eval_scalar(args[0], ctx)) or bool(self.eval_scalar(args[1], ctx))
        if fn == "NOT":
            return not bool(self.eval_scalar(args[0], ctx))
        if fn == "ABS":
            v = self.eval_scalar(args[0], ctx)
            return None if _dax_is_blank(v) else abs(float(v))
        if fn == "ROUND":
            v = self.eval_scalar(args[0], ctx)
            n = int(self.eval_scalar(args[1], ctx))
            return None if _dax_is_blank(v) else round(float(v), n)

        if fn == "RELATED":
            if not args or not isinstance(args[0], ColRefNode):
                raise ValueError("RELATED requires a Table[Column] argument.")
            if not ctx.row_stack:
                raise ValueError("RELATED can only be used inside a row context (e.g., SUMX/AVERAGEX/FILTER).")
            r_tbl, r_data = ctx.row_stack[-1]
            return _lookup_related(r_tbl, r_data, args[0].table, args[0].col)

        # Simple column aggregations
        if fn in ("SUM", "AVERAGE", "MIN", "MAX", "COUNT", "COUNTA", "DISTINCTCOUNT"):
            if not args or not isinstance(args[0], ColRefNode):
                raise ValueError(f"{fn} requires a Table[Column] argument.")
            filtered = _get_filtered_tables(ctx)
            df = filtered[args[0].table]
            if args[0].col not in df.columns:
                raise ValueError(f"Column '{args[0].col}' not found in '{args[0].table}'.")
            ser = df[args[0].col].dropna()
            if ser.empty:
                return 0 if fn in ("COUNT", "COUNTA", "DISTINCTCOUNT") else None
            if fn == "SUM":
                return float(ser.sum())
            if fn == "AVERAGE":
                return float(ser.mean())
            if fn == "MIN":
                v = ser.min()
                return v.item() if hasattr(v, "item") else v
            if fn == "MAX":
                v = ser.max()
                return v.item() if hasattr(v, "item") else v
            if fn == "COUNT":
                return int(len(ser))
            if fn == "COUNTA":
                return int(len(ser))
            if fn == "DISTINCTCOUNT":
                return int(ser.nunique())

        if fn == "COUNTROWS":
            tname, df = self._eval_table_expr(args[0], ctx)
            return int(len(df))

        if fn in ("SELECTEDVALUE", "HASONEVALUE"):
            if not args or not isinstance(args[0], ColRefNode):
                raise ValueError(f"{fn} requires a Table[Column] argument.")
            filtered = _get_filtered_tables(ctx)
            uniq = filtered[args[0].table][args[0].col].dropna().unique()
            if fn == "HASONEVALUE":
                return len(uniq) == 1
            if len(uniq) == 1:
                v = uniq[0]
                return v.item() if hasattr(v, "item") else v
            return self.eval_scalar(args[1], ctx) if len(args) > 1 else None

        # Iterators: SUMX, AVERAGEX, COUNTX, MINX, MAXX
        if fn in ("SUMX", "AVERAGEX", "COUNTX", "MINX", "MAXX"):
            if len(args) != 2:
                raise ValueError(f"{fn} requires 2 arguments: {fn}(table, expression).")
            tname, df = self._eval_table_expr(args[0], ctx)
            if df.empty:
                return 0 if fn == "COUNTX" else None
            vals = []
            for rec in df.to_dict("records"):
                r_ctx = ctx.clone()
                r_ctx.row_stack.append((tname, rec))
                v = self.eval_scalar(args[1], r_ctx)
                if not _dax_is_blank(v):
                    vals.append(float(v))
            if not vals:
                return 0 if fn == "COUNTX" else None
            if fn == "SUMX":
                return sum(vals)
            if fn == "AVERAGEX":
                return sum(vals) / len(vals)
            if fn == "COUNTX":
                return len(vals)
            if fn == "MINX":
                return min(vals)
            if fn == "MAXX":
                return max(vals)

        # CALCULATE(expr, filter1, ...)
        if fn == "CALCULATE":
            if not args:
                raise ValueError("CALCULATE requires at least 1 argument.")
            new_ctx = self._apply_context_transition(ctx)
            for f_arg in args[1:]:
                self._apply_calculate_filter(f_arg, ctx, new_ctx)
            return self.eval_scalar(args[0], new_ctx)

        # TOTALYTD(expr, dim_date[full_date])
        if fn == "TOTALYTD":
            if len(args) < 2:
                raise ValueError("TOTALYTD requires (expression, dates_column).")
            synth = CallNode("CALCULATE", [args[0], CallNode("DATESYTD", [args[1]])])
            return self.eval_scalar(synth, ctx)

        # RANKX(table, expr [, value] [, order] [, ties])
        if fn == "RANKX":
            if len(args) < 2:
                raise ValueError("RANKX requires at least (table, expression).")
            tname, df = self._eval_table_expr(args[0], ctx)
            if df.empty:
                return None
            # Check order (default DESC = 0, ASC = 1)
            order_val = 0
            if len(args) >= 4 and not (isinstance(args[3], LiteralNode) and args[3].val is None):
                ov = self.eval_scalar(args[3], ctx)
                if isinstance(ov, str):
                    order_val = 1 if ov.upper() == "ASC" else 0
                elif ov is not None:
                    order_val = int(ov)
            # Current value (context-evaluated)
            cur_val = self.eval_scalar(args[1], ctx)
            if _dax_is_blank(cur_val):
                return None
            cur_num = float(cur_val)

            # Evaluate expr across all rows of table with context transition
            scores = []
            for rec in df.to_dict("records"):
                r_ctx = ctx.clone()
                r_ctx.row_stack.append((tname, rec))
                # Context transition if expression uses aggregation/CALCULATE
                t_ctx = self._apply_context_transition(r_ctx)
                v = self.eval_scalar(args[1], t_ctx)
                if not _dax_is_blank(v):
                    scores.append(float(v))

            if not scores:
                return None
            if order_val == 0:  # DESC
                better = sum(1 for s in scores if s > cur_num + 1e-9)
            else:  # ASC
                better = sum(1 for s in scores if s < cur_num - 1e-9)
            return better + 1

        raise ValueError(f"Unsupported DAX function '{fn}'.")


def _build_slicer_filters(slicers: dict[str, list[Any]] | None) -> dict[tuple[str, str], set[Any]]:
    out: dict[tuple[str, str], set[Any]] = {}
    if not slicers:
        return out
    col_map = {
        "year": ("dim_date", "year"),
        "quarter_label": ("dim_date", "quarter_label"),
        "region": ("dim_customers", "region"),
        "segment": ("dim_customers", "segment"),
        "category": ("dim_products", "category"),
        "status": ("fact_orders", "status"),
        "channel": ("fact_orders", "channel"),
    }
    for k, vals in slicers.items():
        if not vals:
            continue
        if "[" in k:
            tc = parse_col_ref(k)
        elif k.lower() in col_map:
            tc = col_map[k.lower()]
        else:
            continue
        out[tc] = set(vals)
    return out


def _group_col_spec(group_by: str) -> tuple[str, str]:
    presets = {
        "category": ("dim_products", "category"),
        "region": ("dim_customers", "region"),
        "segment": ("dim_customers", "segment"),
        "year": ("dim_date", "year"),
        "year_month": ("dim_date", "year_month"),
        "quarter_label": ("dim_date", "quarter_label"),
        "channel": ("fact_orders", "channel"),
        "status": ("fact_orders", "status"),
    }
    if group_by.lower() in presets:
        return presets[group_by.lower()]
    if "[" in group_by:
        return parse_col_ref(group_by)
    return ("dim_products", "category")


def _norm_dax_out(val: Any) -> Any:
    if _dax_is_blank(val):
        return None
    if isinstance(val, (np.integer,)):
        return int(val)
    if isinstance(val, (np.floating, float)):
        f = float(val)
        return int(round(f)) if abs(f - round(f)) < 1e-9 else round(f, 4)
    if isinstance(val, (np.bool_, bool)):
        return bool(val)
    return val


def evaluate_dax_pivot(
    dax_formula: str,
    group_by: str = "category",
    slicers: dict[str, list[Any]] | None = None,
) -> dict[str, Any]:
    """Evaluate a DAX measure across every group_by value + Grand Total under given slicers."""
    try:
        ast = parse_dax(dax_formula)
    except Exception as exc:
        return {"ok": False, "error": str(exc), "rows": [], "grand_total": None, "group_by": group_by}

    tables = _get_tables()
    gtbl, gcol = _group_col_spec(group_by)
    slicer_cf = _build_slicer_filters(slicers)

    # Determine visible group values under slicer filters
    slicer_ctx = FilterContext(col_filters=slicer_cf, slicer_filters=slicer_cf)
    filtered_for_axis = _get_filtered_tables(slicer_ctx)
    axis_vals = sorted(filtered_for_axis[gtbl][gcol].dropna().unique().tolist())

    ev = DaxEvaluator()
    rows_out = []
    try:
        for val in axis_vals:
            row_cf = dict(slicer_cf)
            row_cf[(gtbl, gcol)] = {val}
            r_ctx = FilterContext(col_filters=row_cf, slicer_filters=slicer_cf)
            res_val = _norm_dax_out(ev.eval_scalar(ast, r_ctx))
            rows_out.append({"label": val.item() if hasattr(val, "item") else val, "value": res_val})

        total_ctx = FilterContext(col_filters=slicer_cf, slicer_filters=slicer_cf)
        grand_total = _norm_dax_out(ev.eval_scalar(ast, total_ctx))
    except Exception as exc:
        return {"ok": False, "error": str(exc), "rows": [], "grand_total": None, "group_by": group_by}

    return {
        "ok": True,
        "error": None,
        "group_by": f"{gtbl}[{gcol}]",
        "slicers": slicers or {},
        "rows": rows_out,
        "grand_total": grand_total,
    }


def _dax_vals_equal(a: Any, b: Any, tol: float = 0.02) -> bool:
    na = _norm_dax_out(a)
    nb = _norm_dax_out(b)
    if na is None and nb is None:
        return True
    if na is None or nb is None:
        return False
    if isinstance(na, bool) or isinstance(nb, bool):
        return bool(na) == bool(nb)
    if isinstance(na, (int, float)) and isinstance(nb, (int, float)):
        return abs(float(na) - float(nb)) <= tol
    return str(na).strip().lower() == str(nb).strip().lower()


def grade_dax(
    user_dax: str,
    reference_dax: str,
    primary_group_by: str = "category",
    primary_slicers: dict[str, list[Any]] | None = None,
    test_contexts: list[dict[str, Any]] | None = None,
    required_patterns: list[tuple[str, str]] | None = None,
) -> dict[str, Any]:
    """
    Grade a DAX measure across the primary pivot AND multiple hidden filter contexts
    so hardcoded numbers or broken filter-context logic cannot pass.
    """
    cleaned = _strip_dax_comments(user_dax)
    expr_only = _strip_measure_header(cleaned)
    if re.fullmatch(r"-?\d+(?:\.\d+)?", expr_only):
        return {
            "passed": False,
            "feedback": "Hardcoded numeric constant detected. Write a dynamic DAX measure using table/column functions.",
            "pivot": {"ok": False, "error": "Hardcoded constant", "rows": [], "grand_total": None},
            "expected_pivot": None,
        }

    primary_user = evaluate_dax_pivot(user_dax, group_by=primary_group_by, slicers=primary_slicers)
    if not primary_user["ok"]:
        return {
            "passed": False,
            "feedback": f"DAX Syntax / Evaluation Error: {primary_user['error']}",
            "pivot": primary_user,
            "expected_pivot": None,
        }

    if required_patterns:
        for pat, msg in required_patterns:
            if not re.search(pat, cleaned, re.IGNORECASE):
                primary_ref = evaluate_dax_pivot(reference_dax, group_by=primary_group_by, slicers=primary_slicers)
                return {
                    "passed": False,
                    "feedback": f"Requirement check: {msg}",
                    "pivot": primary_user,
                    "expected_pivot": primary_ref,
                }

    contexts = [
        {"group_by": primary_group_by, "slicers": primary_slicers or {}, "label": "Primary Pivot"}
    ]
    if test_contexts:
        contexts.extend(test_contexts)

    primary_ref = evaluate_dax_pivot(reference_dax, group_by=primary_group_by, slicers=primary_slicers)

    for ctx_spec in contexts:
        gb = ctx_spec.get("group_by", primary_group_by)
        sl = ctx_spec.get("slicers", {})
        lbl = ctx_spec.get("label", f"Context {gb} {sl}")
        u_piv = primary_user if lbl == "Primary Pivot" else evaluate_dax_pivot(user_dax, group_by=gb, slicers=sl)
        r_piv = primary_ref if lbl == "Primary Pivot" else evaluate_dax_pivot(reference_dax, group_by=gb, slicers=sl)

        if not u_piv["ok"]:
            return {
                "passed": False,
                "feedback": f"Error under {lbl}: {u_piv['error']}",
                "pivot": primary_user,
                "expected_pivot": primary_ref,
            }

        u_map = {r["label"]: r["value"] for r in u_piv["rows"]}
        r_map = {r["label"]: r["value"] for r in r_piv["rows"]}

        for k, exp_v in r_map.items():
            act_v = u_map.get(k)
            if not _dax_vals_equal(act_v, exp_v):
                return {
                    "passed": False,
                    "feedback": (
                        f"Filter-context mismatch ({lbl}) for '{k}': "
                        f"got {act_v}, expected {exp_v}."
                    ),
                    "pivot": primary_user,
                    "expected_pivot": primary_ref,
                }

        if not _dax_vals_equal(u_piv["grand_total"], r_piv["grand_total"]):
            return {
                "passed": False,
                "feedback": (
                    f"Grand Total mismatch ({lbl}): "
                    f"got {u_piv['grand_total']}, expected {r_piv['grand_total']}."
                ),
                "pivot": primary_user,
                "expected_pivot": primary_ref,
            }

    return {
        "passed": True,
        "feedback": f"Passed across all {len(contexts)} filter-context & slicer checks (including Grand Total)!",
        "pivot": primary_user,
        "expected_pivot": None,
    }
