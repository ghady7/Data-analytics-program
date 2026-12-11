"""In-memory Excel formula parser, evaluator, dynamic array spill engine, and .xlsx verifier."""

from __future__ import annotations

import io
import math
import re
from datetime import date, datetime
from typing import Any

import openpyxl

from app.data_generator import ensure_data_ready


class ExcelError(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def col_letters_to_idx(letters: str) -> int:
    idx = 0
    for ch in letters.upper():
        idx = idx * 26 + (ord(ch) - ord("A") + 1)
    return idx


def idx_to_col_letters(idx: int) -> str:
    res = ""
    while idx > 0:
        idx, rem = divmod(idx - 1, 26)
        res = chr(ord("A") + rem) + res
    return res


def parse_cell_ref(ref: str) -> tuple[bool, int, bool, int]:
    m = re.fullmatch(r"(\$?)([A-Za-z]+)(\$?)(\d+)", ref.strip())
    if not m:
        raise ExcelError("#REF!")
    col_abs = m.group(1) == "$"
    col = col_letters_to_idx(m.group(2))
    row_abs = m.group(3) == "$"
    row = int(m.group(4))
    return col_abs, col, row_abs, row


def format_cell_ref(col: int, row: int) -> str:
    return f"{idx_to_col_letters(col)}{row}"


def shift_formula_refs(formula: str, col_delta: int, row_delta: int) -> str:
    """Shift relative cell references in a formula while preserving $ locks and string literals."""
    if col_delta == 0 and row_delta == 0:
        return formula
    out: list[str] = []
    i = 0
    n = len(formula)
    ref_re = re.compile(r"(?:([A-Za-z_][A-Za-z0-9_]*|'[A-Za-z0-9_ ]+')!)?(\$?)([A-Za-z]{1,3})(\$?)(\d+)(?!\w)")
    while i < n:
        if formula[i] == '"':
            j = i + 1
            while j < n:
                if formula[j] == '"':
                    if j + 1 < n and formula[j + 1] == '"':
                        j += 2
                    else:
                        j += 1
                        break
                else:
                    j += 1
            out.append(formula[i:j])
            i = j
            continue
        m = ref_re.match(formula, i)
        if m and (i == 0 or not (formula[i - 1].isalnum() or formula[i - 1] == "_")):
            # Do not shift if followed immediately by '(' (function name)
            end_pos = m.end()
            if end_pos < n and formula[end_pos] == "(":
                out.append(formula[i])
                i += 1
                continue
            sheet_prefix = f"{m.group(1)}!" if m.group(1) else ""
            col_abs = m.group(2)
            col_idx = col_letters_to_idx(m.group(3))
            row_abs = m.group(4)
            row_idx = int(m.group(5))
            new_col = col_idx if col_abs else max(1, col_idx + col_delta)
            new_row = row_idx if row_abs else max(1, row_idx + row_delta)
            out.append(f"{sheet_prefix}{col_abs}{idx_to_col_letters(new_col)}{row_abs}{new_row}")
            i = end_pos
            continue
        out.append(formula[i])
        i += 1
    return "".join(out)


class _Token:
    def __init__(self, kind: str, value: Any):
        self.kind = kind
        self.value = value


def _tokenize(expr: str) -> list[_Token]:
    tokens: list[_Token] = []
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
            tokens.append(_Token("STRING", "".join(chars)))
            i = j
            continue
        if ch.isdigit() or (ch == "." and i + 1 < n and expr[i + 1].isdigit()):
            m = re.match(r"\d+(?:\.\d+)?(?:[eE][+-]?\d+)?%?", expr[i:])
            assert m is not None
            raw_num = m.group(0)
            if raw_num.endswith("%"):
                val = float(raw_num[:-1]) / 100.0
            else:
                val = float(raw_num) if ("." in raw_num or "e" in raw_num.lower()) else int(raw_num)
            tokens.append(_Token("NUMBER", val))
            i += len(raw_num)
            continue
        if expr[i:i + 2] in ("<>", "<=", ">="):
            tokens.append(_Token("OP", expr[i:i + 2]))
            i += 2
            continue
        if ch in "+-*/^&=<>(),:":
            kind_map = {"(": "LPAREN", ")": "RPAREN", ",": "COMMA", ":": "COLON"}
            tokens.append(_Token(kind_map.get(ch, "OP"), ch))
            i += 1
            continue
        # Quoted sheet ref like 'Sheet Name'!A1
        if ch == "'":
            j = expr.find("'", i + 1)
            if j != -1 and j + 1 < n and expr[j + 1] == "!":
                sheet = expr[i + 1:j]
                tokens.append(_Token("SHEET", sheet))
                i = j + 2
                continue
        # Identifiers, function names (including RANK.EQ), cell refs ($A$1)
        m = re.match(r"[\$A-Za-z_][\$A-Za-z0-9_.]*", expr[i:])
        if m:
            word = m.group(0)
            i += len(word)
            if i < n and expr[i] == "!":
                tokens.append(_Token("SHEET", word))
                i += 1
                continue
            upper = word.upper()
            if upper == "TRUE":
                tokens.append(_Token("BOOL", True))
            elif upper == "FALSE":
                tokens.append(_Token("BOOL", False))
            else:
                tokens.append(_Token("IDENT", word))
            continue
        raise ExcelError("#NAME?")
    tokens.append(_Token("EOF", None))
    return tokens


def _to_number(val: Any) -> float:
    if isinstance(val, ExcelError):
        raise val
    if val is None or val == "":
        return 0.0
    if isinstance(val, bool):
        return 1.0 if val else 0.0
    if isinstance(val, (int, float)):
        return float(val)
    if isinstance(val, str):
        s = val.strip().replace("$", "").replace(",", "")
        if s.endswith("%"):
            try:
                return float(s[:-1]) / 100.0
            except ValueError:
                raise ExcelError("#VALUE!")
        try:
            return float(s)
        except ValueError:
            raise ExcelError("#VALUE!")
    raise ExcelError("#VALUE!")


def _to_bool(val: Any) -> bool:
    if isinstance(val, ExcelError):
        raise val
    if isinstance(val, bool):
        return val
    if isinstance(val, (int, float)):
        return val != 0
    if isinstance(val, str):
        if val.upper() == "TRUE":
            return True
        if val.upper() == "FALSE":
            return False
    raise ExcelError("#VALUE!")


def _is_array(val: Any) -> bool:
    return isinstance(val, list)


def _flatten(val: Any) -> list[Any]:
    if not isinstance(val, list):
        return [val]
    out: list[Any] = []
    for item in val:
        if isinstance(item, list):
            out.extend(item)
        else:
            out.append(item)
    return out


def _as_2d(val: Any) -> list[list[Any]]:
    if not isinstance(val, list):
        return [[val]]
    if not val:
        return [[]]
    if isinstance(val[0], list):
        return val
    return [[x] for x in val]


def _parse_date_val(val: Any) -> date | None:
    if isinstance(val, datetime):
        return val.date()
    if isinstance(val, date):
        return val
    if isinstance(val, str):
        s = val.strip()[:10]
        for fmt in ("%Y-%m-%d", "%m/%d/%Y"):
            try:
                return datetime.strptime(s, fmt).date()
            except ValueError:
                pass
    return None


def _matches_criteria(cell_val: Any, criteria: Any) -> bool:
    if isinstance(cell_val, ExcelError):
        return False
    crit_str = str(criteria) if criteria is not None else ""
    if isinstance(criteria, (int, float)) and not isinstance(criteria, bool):
        try:
            return float(cell_val) == float(criteria)
        except Exception:
            return False
    if isinstance(criteria, bool):
        return bool(cell_val) == criteria

    for op in ("<>", "<=", ">=", "=", "<", ">"):
        if crit_str.startswith(op):
            rhs = crit_str[len(op):]
            if op == "=" and rhs == "":
                return cell_val is None or cell_val == ""
            if op == "<>" and rhs == "":
                return cell_val is not None and cell_val != ""
            try:
                rhs_num = float(rhs)
                lhs_num = float(cell_val)
                if op == "=":
                    return lhs_num == rhs_num
                if op == "<>":
                    return lhs_num != rhs_num
                if op == "<=":
                    return lhs_num <= rhs_num
                if op == ">=":
                    return lhs_num >= rhs_num
                if op == "<":
                    return lhs_num < rhs_num
                if op == ">":
                    return lhs_num > rhs_num
            except Exception:
                lhs_s = "" if cell_val is None else str(cell_val).lower()
                rhs_s = rhs.lower()
                if op == "=":
                    return lhs_s == rhs_s
                if op == "<>":
                    return lhs_s != rhs_s
                if op == "<=":
                    return lhs_s <= rhs_s
                if op == ">=":
                    return lhs_s >= rhs_s
                if op == "<":
                    return lhs_s < rhs_s
                if op == ">":
                    return lhs_s > rhs_s

    # Wildcard match (* and ?)
    if "*" in crit_str or "?" in crit_str:
        regex = "^" + re.escape(crit_str).replace(r"\*", ".*").replace(r"\?", ".") + "$"
        target = "" if cell_val is None else str(cell_val)
        return re.match(regex, target, re.IGNORECASE) is not None

    if cell_val is None:
        return crit_str == ""
    if isinstance(cell_val, (int, float)) and not isinstance(cell_val, bool):
        try:
            return float(cell_val) == float(crit_str)
        except Exception:
            return False
    return str(cell_val).strip().lower() == crit_str.strip().lower()


def _compare_values(a: Any, b: Any, op: str) -> bool:
    if isinstance(a, ExcelError):
        raise a
    if isinstance(b, ExcelError):
        raise b
    if a is None:
        a = "" if isinstance(b, str) else 0
    if b is None:
        b = "" if isinstance(a, str) else 0
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool) and not isinstance(b, bool):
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


def _elementwise_binop(lhs: Any, rhs: Any, op_fn) -> Any:
    la = _is_array(lhs)
    rb = _is_array(rhs)
    if not la and not rb:
        return op_fn(lhs, rhs)
    l2 = _as_2d(lhs)
    r2 = _as_2d(rhs)
    rows = max(len(l2), len(r2))
    cols = max(len(l2[0]), len(r2[0]))
    out = []
    for r in range(rows):
        row_out = []
        for c in range(cols):
            lv = l2[r if r < len(l2) else 0][c if c < len(l2[0]) else 0]
            rv = r2[r if r < len(r2) else 0][c if c < len(r2[0]) else 0]
            row_out.append(op_fn(lv, rv))
        out.append(row_out)
    return out


class ExcelWorkbookEvaluator:
    """Evaluates Excel formulas against a multi-sheet grid dictionary."""

    def __init__(self, sheets: dict[str, list[list[Any]]], default_sheet: str = "Sheet1"):
        # Normalize sheet names case-insensitively
        self.sheets = {k: [list(row) for row in rows] for k, rows in sheets.items()}
        self.sheet_map = {k.lower(): k for k in self.sheets}
        self.default_sheet = default_sheet

    def get_cell(self, sheet_name: str, col: int, row: int) -> Any:
        key = self.sheet_map.get(sheet_name.lower())
        if not key:
            raise ExcelError("#REF!")
        grid = self.sheets[key]
        if row < 1 or row > len(grid) or col < 1 or col > len(grid[row - 1]):
            return None
        return grid[row - 1][col - 1]

    def get_range(self, sheet_name: str, c1: int, r1: int, c2: int, r2: int) -> list[list[Any]]:
        r_start, r_end = min(r1, r2), max(r1, r2)
        c_start, c_end = min(c1, c2), max(c1, c2)
        out = []
        for r in range(r_start, r_end + 1):
            row_vals = []
            for c in range(c_start, c_end + 1):
                row_vals.append(self.get_cell(sheet_name, c, r))
            out.append(row_vals)
        return out

    def evaluate(self, formula: str, current_sheet: str | None = None) -> Any:
        if not isinstance(formula, str) or not formula.strip().startswith("="):
            return formula
        expr = formula.strip()[1:].strip()
        tokens = _tokenize(expr)
        parser = _ExcelParser(tokens, self, current_sheet or self.default_sheet)
        val = parser.parse_expr({})
        return val


class _ExcelParser:
    def __init__(self, tokens: list[_Token], evaluator: ExcelWorkbookEvaluator, sheet: str):
        self.tokens = tokens
        self.pos = 0
        self.ev = evaluator
        self.sheet = sheet

    def peek(self, offset: int = 0) -> _Token:
        idx = self.pos + offset
        if idx >= len(self.tokens):
            return self.tokens[-1]
        return self.tokens[idx]

    def consume(self) -> _Token:
        tok = self.tokens[self.pos]
        self.pos += 1
        return tok

    def parse_expr(self, env: dict[str, Any]) -> Any:
        return self.parse_compare(env)

    def parse_compare(self, env: dict[str, Any]) -> Any:
        left = self.parse_concat(env)
        while self.peek().kind == "OP" and self.peek().value in ("=", "<>", "<", "<=", ">", ">="):
            op = self.consume().value
            right = self.parse_concat(env)
            left = _elementwise_binop(left, right, lambda a, b, _op=op: _compare_values(a, b, _op))
        return left

    def parse_concat(self, env: dict[str, Any]) -> Any:
        left = self.parse_add(env)
        while self.peek().kind == "OP" and self.peek().value == "&":
            self.consume()
            right = self.parse_add(env)
            left = _elementwise_binop(
                left,
                right,
                lambda a, b: ("" if a is None else str(a)) + ("" if b is None else str(b)),
            )
        return left

    def parse_add(self, env: dict[str, Any]) -> Any:
        left = self.parse_mul(env)
        while self.peek().kind == "OP" and self.peek().value in ("+", "-"):
            op = self.consume().value
            right = self.parse_mul(env)
            if op == "+":
                left = _elementwise_binop(left, right, lambda a, b: _to_number(a) + _to_number(b))
            else:
                left = _elementwise_binop(left, right, lambda a, b: _to_number(a) - _to_number(b))
        return left

    def parse_mul(self, env: dict[str, Any]) -> Any:
        left = self.parse_pow(env)
        while self.peek().kind == "OP" and self.peek().value in ("*", "/"):
            op = self.consume().value
            right = self.parse_pow(env)
            if op == "*":
                left = _elementwise_binop(left, right, lambda a, b: _to_number(a) * _to_number(b))
            else:
                def _div(a, b):
                    den = _to_number(b)
                    if den == 0:
                        raise ExcelError("#DIV/0!")
                    return _to_number(a) / den
                left = _elementwise_binop(left, right, _div)
        return left

    def parse_pow(self, env: dict[str, Any]) -> Any:
        left = self.parse_unary(env)
        if self.peek().kind == "OP" and self.peek().value == "^":
            self.consume()
            right = self.parse_pow(env)
            left = _elementwise_binop(left, right, lambda a, b: _to_number(a) ** _to_number(b))
        return left

    def parse_unary(self, env: dict[str, Any]) -> Any:
        if self.peek().kind == "OP" and self.peek().value in ("+", "-"):
            op = self.consume().value
            val = self.parse_unary(env)
            if op == "-":
                return _elementwise_binop(val, 0, lambda a, _: -_to_number(a))
            return _elementwise_binop(val, 0, lambda a, _: _to_number(a))
        return self.parse_primary(env)

    def _skip_expr_raw(self) -> None:
        """Skip over an expression without evaluating (for lazy IF/IFERROR/LET branches)."""
        depth = 0
        while self.peek().kind != "EOF":
            k = self.peek().kind
            if k == "LPAREN":
                depth += 1
            elif k == "RPAREN":
                if depth == 0:
                    return
                depth -= 1
            elif k == "COMMA" and depth == 0:
                return
            self.consume()

    def parse_primary(self, env: dict[str, Any]) -> Any:
        tok = self.peek()
        if tok.kind in ("NUMBER", "STRING", "BOOL"):
            self.consume()
            return tok.value
        if tok.kind == "LPAREN":
            self.consume()
            val = self.parse_expr(env)
            if self.peek().kind != "RPAREN":
                raise ExcelError("#VALUE!")
            self.consume()
            return val
        if tok.kind == "SHEET":
            sheet_name = self.consume().value
            if self.peek().kind != "IDENT":
                raise ExcelError("#REF!")
            ref1 = self.consume().value
            if self.peek().kind == "COLON":
                self.consume()
                ref2 = self.consume().value
                _, c1, _, r1 = parse_cell_ref(ref1)
                _, c2, _, r2 = parse_cell_ref(ref2)
                return self.ev.get_range(sheet_name, c1, r1, c2, r2)
            _, c1, _, r1 = parse_cell_ref(ref1)
            return self.ev.get_cell(sheet_name, c1, r1)
        if tok.kind == "IDENT":
            ident = self.consume().value
            # Function call
            if self.peek().kind == "LPAREN":
                return self._parse_function(ident.upper(), env)
            # Range A1:B5
            if self.peek().kind == "COLON":
                self.consume()
                ref2 = self.consume().value
                _, c1, _, r1 = parse_cell_ref(ident)
                _, c2, _, r2 = parse_cell_ref(ref2)
                return self.ev.get_range(self.sheet, c1, r1, c2, r2)
            # Local LET variable
            if ident.lower() in env:
                return env[ident.lower()]
            # Cell reference
            if re.fullmatch(r"\$?[A-Za-z]{1,3}\$?\d+", ident):
                _, c1, _, r1 = parse_cell_ref(ident)
                return self.ev.get_cell(self.sheet, c1, r1)
            raise ExcelError("#NAME?")
        raise ExcelError("#VALUE!")

    def _parse_arg_list(self, env: dict[str, Any]) -> list[Any]:
        args: list[Any] = []
        if self.peek().kind == "RPAREN":
            self.consume()
            return args
        while True:
            args.append(self.parse_expr(env))
            if self.peek().kind == "COMMA":
                self.consume()
            elif self.peek().kind == "RPAREN":
                self.consume()
                break
            else:
                raise ExcelError("#VALUE!")
        return args

    def _parse_function(self, name: str, env: dict[str, Any]) -> Any:
        self.consume()  # LPAREN

        # Lazy special forms: IF, IFERROR, IFNA, LET
        if name == "IF":
            cond = self.parse_expr(env)
            if self.peek().kind != "COMMA":
                raise ExcelError("#VALUE!")
            self.consume()
            cond_bool = _to_bool(cond)
            if cond_bool:
                res = self.parse_expr(env)
                if self.peek().kind == "COMMA":
                    self.consume()
                    self._skip_expr_raw()
                if self.peek().kind != "RPAREN":
                    raise ExcelError("#VALUE!")
                self.consume()
                return res
            else:
                self._skip_expr_raw()
                if self.peek().kind == "COMMA":
                    self.consume()
                    res = self.parse_expr(env)
                else:
                    res = False
                if self.peek().kind != "RPAREN":
                    raise ExcelError("#VALUE!")
                self.consume()
                return res

        if name in ("IFERROR", "IFNA"):
            saved_pos = self.pos
            try:
                val = self.parse_expr(env)
                if isinstance(val, ExcelError):
                    raise val
                if self.peek().kind == "COMMA":
                    self.consume()
                    self._skip_expr_raw()
                if self.peek().kind != "RPAREN":
                    raise ExcelError("#VALUE!")
                self.consume()
                return val
            except ExcelError as err:
                if name == "IFNA" and err.code != "#N/A":
                    raise
                self.pos = saved_pos
                self._skip_expr_raw()
                if self.peek().kind != "COMMA":
                    raise ExcelError("#VALUE!")
                self.consume()
                fallback = self.parse_expr(env)
                if self.peek().kind != "RPAREN":
                    raise ExcelError("#VALUE!")
                self.consume()
                return fallback

        if name == "LET":
            local_env = dict(env)
            while True:
                # Peek ahead: if next two tokens are IDENT + COMMA, it's a binding; otherwise final expr
                if self.peek().kind == "IDENT" and self.peek(1).kind == "COMMA":
                    var_name = self.consume().value.lower()
                    self.consume()  # COMMA
                    var_val = self.parse_expr(local_env)
                    local_env[var_name] = var_val
                    if self.peek().kind != "COMMA":
                        raise ExcelError("#VALUE!")
                    self.consume()
                else:
                    final_val = self.parse_expr(local_env)
                    if self.peek().kind != "RPAREN":
                        raise ExcelError("#VALUE!")
                    self.consume()
                    return final_val

        if name == "IFS":
            while True:
                cond = self.parse_expr(env)
                if self.peek().kind != "COMMA":
                    raise ExcelError("#VALUE!")
                self.consume()
                if _to_bool(cond):
                    val = self.parse_expr(env)
                    while self.peek().kind == "COMMA":
                        self.consume()
                        self._skip_expr_raw()
                    if self.peek().kind != "RPAREN":
                        raise ExcelError("#VALUE!")
                    self.consume()
                    return val
                self._skip_expr_raw()
                if self.peek().kind == "COMMA":
                    self.consume()
                elif self.peek().kind == "RPAREN":
                    self.consume()
                    raise ExcelError("#N/A")
                else:
                    raise ExcelError("#VALUE!")

        args = self._parse_arg_list(env)
        return self._dispatch_func(name, args)

    def _dispatch_func(self, name: str, args: list[Any]) -> Any:
        def nums_from(items: list[Any]) -> list[float]:
            out = []
            for x in items:
                for v in _flatten(x):
                    if isinstance(v, (int, float)) and not isinstance(v, bool):
                        out.append(float(v))
            return out

        if name == "SUM":
            return sum(nums_from(args))
        if name == "AVERAGE":
            vals = nums_from(args)
            if not vals:
                raise ExcelError("#DIV/0!")
            return sum(vals) / len(vals)
        if name == "COUNT":
            return len(nums_from(args))
        if name == "COUNTA":
            return sum(1 for a in args for v in _flatten(a) if v is not None and v != "")
        if name == "MIN":
            vals = nums_from(args)
            return min(vals) if vals else 0
        if name == "MAX":
            vals = nums_from(args)
            return max(vals) if vals else 0
        if name == "MEDIAN":
            vals = sorted(nums_from(args))
            if not vals:
                raise ExcelError("#NUM!")
            m = len(vals) // 2
            return vals[m] if len(vals) % 2 == 1 else (vals[m - 1] + vals[m]) / 2.0
        if name == "SUMPRODUCT":
            arrays = [_flatten(a) for a in args]
            if not arrays:
                return 0.0
            n = len(arrays[0])
            if any(len(a) != n for a in arrays):
                raise ExcelError("#VALUE!")
            total = 0.0
            for i in range(n):
                prod = 1.0
                for a in arrays:
                    v = a[i]
                    if isinstance(v, bool):
                        prod *= 1.0 if v else 0.0
                    elif isinstance(v, (int, float)):
                        prod *= float(v)
                    else:
                        prod *= 0.0
                total += prod
            return total

        if name == "AND":
            vals = [_to_bool(v) for a in args for v in _flatten(a) if v is not None]
            return all(vals)
        if name == "OR":
            vals = [_to_bool(v) for a in args for v in _flatten(a) if v is not None]
            return any(vals)
        if name == "NOT":
            return not _to_bool(args[0])

        if name in ("SUMIF", "AVERAGEIF", "COUNTIF"):
            rng_vals = _flatten(args[0])
            crit = args[1]
            sum_vals = _flatten(args[2]) if len(args) > 2 else rng_vals
            matched = [sum_vals[i] for i, v in enumerate(rng_vals) if i < len(sum_vals) and _matches_criteria(v, crit)]
            if name == "COUNTIF":
                return sum(1 for v in rng_vals if _matches_criteria(v, crit))
            num_matched = [float(v) for v in matched if isinstance(v, (int, float)) and not isinstance(v, bool)]
            if name == "SUMIF":
                return sum(num_matched)
            if not num_matched:
                raise ExcelError("#DIV/0!")
            return sum(num_matched) / len(num_matched)

        if name in ("SUMIFS", "AVERAGEIFS"):
            sum_vals = _flatten(args[0])
            pairs = [( _flatten(args[i]), args[i + 1] ) for i in range(1, len(args) - 1, 2)]
            matched = []
            for idx, sv in enumerate(sum_vals):
                if all(idx < len(cr_rng) and _matches_criteria(cr_rng[idx], crit) for cr_rng, crit in pairs):
                    if isinstance(sv, (int, float)) and not isinstance(sv, bool):
                        matched.append(float(sv))
            if name == "SUMIFS":
                return sum(matched)
            if not matched:
                raise ExcelError("#DIV/0!")
            return sum(matched) / len(matched)

        if name == "COUNTIFS":
            pairs = [(_flatten(args[i]), args[i + 1]) for i in range(0, len(args) - 1, 2)]
            if not pairs:
                return 0
            n = len(pairs[0][0])
            cnt = 0
            for idx in range(n):
                if all(idx < len(cr_rng) and _matches_criteria(cr_rng[idx], crit) for cr_rng, crit in pairs):
                    cnt += 1
            return cnt

        if name == "XLOOKUP":
            lookup_val = args[0]
            lookup_arr = _flatten(args[1])
            ret_2d = _as_2d(args[2])
            if_not_found = args[3] if len(args) > 3 else None
            match_mode = int(args[4]) if len(args) > 4 else 0
            search_mode = int(args[5]) if len(args) > 5 else 1

            indices = range(len(lookup_arr)) if search_mode >= 0 else range(len(lookup_arr) - 1, -1, -1)
            found_idx = None
            if match_mode == 0:
                for i in indices:
                    if _compare_values(lookup_arr[i], lookup_val, "="):
                        found_idx = i
                        break
            elif match_mode == -1:
                best_val = None
                for i in indices:
                    v = lookup_arr[i]
                    if _compare_values(v, lookup_val, "<="):
                        if best_val is None or _compare_values(v, best_val, ">"):
                            best_val = v
                            found_idx = i
            elif match_mode == 1:
                best_val = None
                for i in indices:
                    v = lookup_arr[i]
                    if _compare_values(v, lookup_val, ">="):
                        if best_val is None or _compare_values(v, best_val, "<"):
                            best_val = v
                            found_idx = i

            if found_idx is None:
                if len(args) > 3:
                    return if_not_found
                raise ExcelError("#N/A")
            # Return scalar if 1 column, else row slice
            if len(ret_2d) == 1 and len(ret_2d[0]) > 1:
                return ret_2d[0][found_idx]
            row_res = ret_2d[found_idx]
            return row_res[0] if len(row_res) == 1 else [row_res]

        if name == "VLOOKUP":
            lookup_val = args[0]
            table = _as_2d(args[1])
            col_idx = int(_to_number(args[2])) - 1
            approx = _to_bool(args[3]) if len(args) > 3 else True
            if col_idx < 0 or (table and col_idx >= len(table[0])):
                raise ExcelError("#REF!")
            if not approx:
                for row in table:
                    if _compare_values(row[0], lookup_val, "="):
                        return row[col_idx]
                raise ExcelError("#N/A")
            best = None
            for row in table:
                if _compare_values(row[0], lookup_val, "<="):
                    best = row[col_idx]
            if best is None:
                raise ExcelError("#N/A")
            return best

        if name == "INDEX":
            arr = _as_2d(args[0])
            row_num = int(_to_number(args[1])) if len(args) > 1 and args[1] is not None else 0
            col_num = int(_to_number(args[2])) if len(args) > 2 and args[2] is not None else 1
            if len(arr) == 1 and row_num > 1 and len(args) == 2:
                # 1D horizontal array indexed by single position
                return arr[0][row_num - 1]
            if row_num == 0:
                return [[r[col_num - 1]] for r in arr]
            if col_num == 0:
                return [arr[row_num - 1]]
            if row_num < 1 or row_num > len(arr) or col_num < 1 or col_num > len(arr[0]):
                raise ExcelError("#REF!")
            return arr[row_num - 1][col_num - 1]

        if name == "MATCH":
            lookup_val = args[0]
            arr = _flatten(args[1])
            match_type = int(_to_number(args[2])) if len(args) > 2 else 1
            if match_type == 0:
                for i, v in enumerate(arr, start=1):
                    if _compare_values(v, lookup_val, "="):
                        return i
                raise ExcelError("#N/A")
            elif match_type == 1:
                best_i = None
                for i, v in enumerate(arr, start=1):
                    if _compare_values(v, lookup_val, "<="):
                        best_i = i
                if best_i is None:
                    raise ExcelError("#N/A")
                return best_i
            else:
                best_i = None
                for i, v in enumerate(arr, start=1):
                    if _compare_values(v, lookup_val, ">="):
                        best_i = i
                if best_i is None:
                    raise ExcelError("#N/A")
                return best_i

        if name == "FILTER":
            arr = _as_2d(args[0])
            inc = _flatten(args[1])
            if_empty = args[2] if len(args) > 2 else None
            filtered = [row for row, flag in zip(arr, inc) if flag and bool(flag)]
            if not filtered:
                if len(args) > 2:
                    return if_empty
                raise ExcelError("#CALC!")
            return filtered

        if name == "UNIQUE":
            arr = _as_2d(args[0])
            seen = set()
            out = []
            for row in arr:
                key = tuple(str(x).lower() if isinstance(x, str) else x for x in row)
                if key not in seen:
                    seen.add(key)
                    out.append(row)
            return out

        if name == "SORT":
            arr = _as_2d(args[0])
            sort_idx = int(_to_number(args[1])) - 1 if len(args) > 1 and args[1] is not None else 0
            sort_order = int(_to_number(args[2])) if len(args) > 2 and args[2] is not None else 1
            reverse = sort_order == -1
            def _sk(row):
                v = row[sort_idx]
                if v is None:
                    return (0, 0.0, "")
                if isinstance(v, (int, float)) and not isinstance(v, bool):
                    return (1, float(v), "")
                return (2, 0.0, str(v).lower())
            return sorted(arr, key=_sk, reverse=reverse)

        if name == "SORTBY":
            arr = _as_2d(args[0])
            by_vals = _flatten(args[1])
            sort_order = int(_to_number(args[2])) if len(args) > 2 else 1
            paired = sorted(zip(arr, by_vals), key=lambda p: (0, 0.0, "") if p[1] is None else ((1, float(p[1]), "") if isinstance(p[1], (int, float)) else (2, 0.0, str(p[1]).lower())), reverse=(sort_order == -1))
            return [p[0] for p in paired]

        # String functions
        if name == "LEFT":
            s = "" if args[0] is None else str(args[0])
            n = int(_to_number(args[1])) if len(args) > 1 else 1
            return s[:n]
        if name == "RIGHT":
            s = "" if args[0] is None else str(args[0])
            n = int(_to_number(args[1])) if len(args) > 1 else 1
            return s[-n:] if n > 0 else ""
        if name == "MID":
            s = "" if args[0] is None else str(args[0])
            start = int(_to_number(args[1])) - 1
            length = int(_to_number(args[2]))
            return s[max(0, start):max(0, start) + length]
        if name == "LEN":
            return len("" if args[0] is None else str(args[0]))
        if name == "TRIM":
            s = "" if args[0] is None else str(args[0])
            return re.sub(r"\s+", " ", s.strip())
        if name == "UPPER":
            return ("" if args[0] is None else str(args[0])).upper()
        if name == "LOWER":
            return ("" if args[0] is None else str(args[0])).lower()
        if name == "PROPER":
            return ("" if args[0] is None else str(args[0])).title()
        if name == "SUBSTITUTE":
            s = "" if args[0] is None else str(args[0])
            old = str(args[1])
            new = str(args[2])
            return s.replace(old, new)
        if name in ("FIND", "SEARCH"):
            sub = str(args[0])
            text = "" if args[1] is None else str(args[1])
            start = int(_to_number(args[2])) - 1 if len(args) > 2 else 0
            idx = text.find(sub, start) if name == "FIND" else text.lower().find(sub.lower(), start)
            if idx == -1:
                raise ExcelError("#VALUE!")
            return idx + 1
        if name == "CONCAT":
            return "".join("" if v is None else str(v) for a in args for v in _flatten(a))
        if name == "TEXTJOIN":
            delim = str(args[0])
            ignore_empty = _to_bool(args[1])
            vals = ["" if v is None else str(v) for a in args[2:] for v in _flatten(a)]
            if ignore_empty:
                vals = [v for v in vals if v != ""]
            return delim.join(vals)
        if name == "VALUE":
            return _to_number(args[0])

        # Math & Rounding
        if name == "ROUND":
            return round(_to_number(args[0]), int(_to_number(args[1])))
        if name == "ROUNDUP":
            val = _to_number(args[0])
            digits = int(_to_number(args[1]))
            factor = 10 ** digits
            return math.ceil(val * factor) / factor if val >= 0 else math.floor(val * factor) / factor
        if name == "ROUNDDOWN":
            val = _to_number(args[0])
            digits = int(_to_number(args[1]))
            factor = 10 ** digits
            return math.floor(val * factor) / factor if val >= 0 else math.ceil(val * factor) / factor
        if name == "ABS":
            return abs(_to_number(args[0]))
        if name == "INT":
            return math.floor(_to_number(args[0]))
        if name == "MOD":
            return _to_number(args[0]) % _to_number(args[1])

        if name in ("RANK", "RANK.EQ"):
            num = _to_number(args[0])
            ref_vals = sorted(nums_from([args[1]]), reverse=(int(_to_number(args[2])) == 0 if len(args) > 2 else True))
            for idx, v in enumerate(ref_vals, start=1):
                if abs(v - num) < 1e-9:
                    return idx
            raise ExcelError("#N/A")

        # Date helpers
        if name == "YEAR":
            d = _parse_date_val(args[0])
            if not d:
                raise ExcelError("#VALUE!")
            return d.year
        if name == "MONTH":
            d = _parse_date_val(args[0])
            if not d:
                raise ExcelError("#VALUE!")
            return d.month
        if name == "DAY":
            d = _parse_date_val(args[0])
            if not d:
                raise ExcelError("#VALUE!")
            return d.day
        if name == "DATE":
            return date(int(_to_number(args[0])), int(_to_number(args[1])), int(_to_number(args[2]))).isoformat()
        if name == "TEXT":
            val = args[0]
            fmt = str(args[1]).lower()
            d = _parse_date_val(val)
            if d:
                if "yyyy-mm" in fmt:
                    return d.strftime("%Y-%m")
                if "mmm" in fmt:
                    return d.strftime("%b")
            if "%" in fmt and isinstance(val, (int, float)):
                return f"{val * 100:.1f}%"
            return str(val)

        raise ExcelError("#NAME?")


def _norm_excel_val(val: Any) -> Any:
    if isinstance(val, ExcelError):
        return val.code
    if isinstance(val, float):
        if abs(val - round(val)) < 1e-9:
            return int(round(val))
        return round(val, 6)
    return val


def _excel_vals_equal(a: Any, b: Any, tol: float = 0.01) -> bool:
    na = _norm_excel_val(a)
    nb = _norm_excel_val(b)
    if na is None and nb is None:
        return True
    if na is None or nb is None:
        return False
    if isinstance(na, bool) or isinstance(nb, bool):
        return bool(na) == bool(nb)
    if isinstance(na, (int, float)) and isinstance(nb, (int, float)):
        return abs(float(na) - float(nb)) <= tol
    return str(na).strip().lower() == str(nb).strip().lower()


def evaluate_excel_challenge(spec: dict[str, Any], user_formula: str, submit: bool = False) -> dict[str, Any]:
    """
    Evaluate and optionally grade an Excel challenge.
    spec fields:
      - sheets: dict[sheet_name, 2D grid]
      - active_sheet: str
      - mode: "cells" | "spill"
      - anchor_cell: str (e.g., "F2" or "H2")
      - target_cells: list[str] (for "cells" mode, e.g. ["F2", "F3", ...])
      - reference_formula: str
      - required_functions: optional list[str]
    """
    sheets_copy = {k: [list(r) for r in rows] for k, rows in spec["sheets"].items()}
    active = spec.get("active_sheet", list(sheets_copy.keys())[0])
    mode = spec.get("mode", "cells")
    anchor = spec["anchor_cell"]
    _, anchor_c, _, anchor_r = parse_cell_ref(anchor)

    formula = user_formula.strip()
    if not formula.startswith("="):
        return {
            "ok": False,
            "passed": False,
            "error": "Excel formulas must begin with '=' (hardcoded literal answers are not accepted).",
            "feedback": "Enter a dynamic Excel formula starting with '='.",
            "grid": sheets_copy[active],
            "active_sheet": active,
            "cell_results": [],
        }

    # Check if user just wrote =1234.56 (pure literal)
    if re.fullmatch(r"=\s*-?\d+(?:\.\d+)?\s*", formula) or re.fullmatch(r'=\s*"[^"]*"\s*', formula):
        return {
            "ok": False,
            "passed": False,
            "error": "Hardcoded value detected. Write a real formula referencing the sheet cells/ranges.",
            "feedback": "Hardcoded value detected. Use cell/range references and Excel functions.",
            "grid": sheets_copy[active],
            "active_sheet": active,
            "cell_results": [],
        }

    ev_user = ExcelWorkbookEvaluator(sheets_copy, default_sheet=active)
    ev_ref = ExcelWorkbookEvaluator(spec["sheets"], default_sheet=active)

    cell_results: list[dict[str, Any]] = []

    if mode == "spill":
        try:
            u_out = _as_2d(ev_user.evaluate(formula, current_sheet=active))
        except ExcelError as err:
            return {
                "ok": False,
                "passed": False,
                "error": f"Formula returned {err.code}",
                "feedback": f"Formula evaluated to Excel error {err.code}.",
                "grid": sheets_copy[active],
                "active_sheet": active,
                "cell_results": [],
            }
        r_out = _as_2d(ev_ref.evaluate(spec["reference_formula"], current_sheet=active))

        # Write spilled values into sheets_copy[active]
        grid = sheets_copy[active]
        needed_rows = anchor_r - 1 + max(len(u_out), len(r_out))
        needed_cols = anchor_c - 1 + max(len(u_out[0]) if u_out else 1, len(r_out[0]) if r_out else 1)
        while len(grid) < needed_rows:
            grid.append([None] * max(needed_cols, len(grid[0]) if grid else 1))
        for row in grid:
            while len(row) < needed_cols:
                row.append(None)

        all_match = len(u_out) == len(r_out) and (len(u_out[0]) if u_out else 0) == (len(r_out[0]) if r_out else 0)
        for dr in range(max(len(u_out), len(r_out))):
            for dc in range(max(len(u_out[0]) if u_out else 0, len(r_out[0]) if r_out else 0)):
                u_v = _norm_excel_val(u_out[dr][dc]) if dr < len(u_out) and dc < len(u_out[dr]) else None
                r_v = _norm_excel_val(r_out[dr][dc]) if dr < len(r_out) and dc < len(r_out[dr]) else None
                cell_ref = format_cell_ref(anchor_c + dc, anchor_r + dr)
                if dr < len(u_out) and dc < len(u_out[dr]):
                    grid[anchor_r - 1 + dr][anchor_c - 1 + dc] = u_v
                match = _excel_vals_equal(u_v, r_v)
                if not match:
                    all_match = False
                cell_results.append({
                    "cell": cell_ref,
                    "actual": u_v,
                    "expected": r_v if submit else None,
                    "match": match,
                })

        if submit and spec.get("required_functions"):
            upper_f = formula.upper()
            for fn in spec["required_functions"]:
                if fn.upper() not in upper_f:
                    return {
                        "ok": True,
                        "passed": False,
                        "error": None,
                        "feedback": f"Formula output matches, but this drill requires using `{fn}`.",
                        "grid": grid,
                        "active_sheet": active,
                        "cell_results": cell_results,
                    }

        passed = all_match
        feedback = (
            f"Dynamic array spilled {len(r_out)}x{len(r_out[0])} cells accurately!"
            if passed
            else f"Spill output mismatch (got {len(u_out)}x{len(u_out[0]) if u_out else 0}, expected {len(r_out)}x{len(r_out[0])})."
        )
        return {
            "ok": True,
            "passed": passed if submit else None,
            "error": None,
            "feedback": feedback,
            "grid": grid,
            "active_sheet": active,
            "cell_results": cell_results,
        }

    # "cells" mode (single cell or fill-down column)
    targets = spec.get("target_cells") or [anchor]
    grid = sheets_copy[active]
    all_match = True
    first_err = None

    for t_ref in targets:
        _, tc, _, tr = parse_cell_ref(t_ref)
        dc = tc - anchor_c
        dr = tr - anchor_r
        shifted_u = shift_formula_refs(formula, dc, dr)
        shifted_r = shift_formula_refs(spec["reference_formula"], dc, dr)
        try:
            u_val = _norm_excel_val(ev_user.evaluate(shifted_u, current_sheet=active))
        except ExcelError as err:
            u_val = err.code
            if first_err is None:
                first_err = f"Cell {t_ref} evaluated to {err.code}"
        r_val = _norm_excel_val(ev_ref.evaluate(shifted_r, current_sheet=active))

        while len(grid) < tr:
            grid.append([None] * max(tc, len(grid[0]) if grid else 1))
        while len(grid[tr - 1]) < tc:
            grid[tr - 1].append(None)
        grid[tr - 1][tc - 1] = u_val

        match = _excel_vals_equal(u_val, r_val)
        if not match:
            all_match = False
        cell_results.append({
            "cell": t_ref,
            "formula_used": shifted_u,
            "actual": u_val,
            "expected": r_val if submit else None,
            "match": match,
        })

    if submit and spec.get("required_functions") and all_match:
        upper_f = formula.upper()
        for fn in spec["required_functions"]:
            if fn.upper() not in upper_f:
                return {
                    "ok": True,
                    "passed": False,
                    "error": None,
                    "feedback": f"Values match, but this drill requires using `{fn}`.",
                    "grid": grid,
                    "active_sheet": active,
                    "cell_results": cell_results,
                }

    if not submit:
        return {
            "ok": first_err is None,
            "passed": None,
            "error": first_err,
            "feedback": first_err or f"Evaluated {len(targets)} cell(s).",
            "grid": grid,
            "active_sheet": active,
            "cell_results": cell_results,
        }

    if all_match:
        return {
            "ok": True,
            "passed": True,
            "error": None,
            "feedback": f"All {len(targets)} target cell(s) match accurately!",
            "grid": grid,
            "active_sheet": active,
            "cell_results": cell_results,
        }

    bad = [c for c in cell_results if not c["match"]]
    first_bad = bad[0]
    return {
        "ok": True,
        "passed": False,
        "error": first_err,
        "feedback": (
            f"Mismatch in {len(bad)}/{len(targets)} cell(s). First mismatch at {first_bad['cell']}: "
            f"got {first_bad['actual']}, expected {first_bad['expected']}."
        ),
        "grid": grid,
        "active_sheet": active,
        "cell_results": cell_results,
    }


def verify_uploaded_xlsx(file_bytes: bytes) -> dict[str, Any]:
    """Verify formulas/values inside a user-uploaded novacart_excel_practice.xlsx workbook."""
    ensure_data_ready()
    wb_f = openpyxl.load_workbook(io.BytesIO(file_bytes), data_only=False)
    wb_v = openpyxl.load_workbook(io.BytesIO(file_bytes), data_only=True)
    if "Practice_Tasks" not in wb_f.sheetnames:
        return {"ok": False, "error": "Worksheet 'Practice_Tasks' not found in uploaded workbook.", "tasks": []}

    # Build sheets dictionary from uploaded workbook so we can evaluate user formulas directly even if Excel didn't cache values
    sheets_data: dict[str, list[list[Any]]] = {}
    for sname in wb_v.sheetnames:
        ws = wb_v[sname]
        rows = []
        for row in ws.iter_rows(values_only=True):
            rows.append([v.strftime("%Y-%m-%d") if isinstance(v, (datetime, date)) else v for v in row])
        sheets_data[sname] = rows

    ev = ExcelWorkbookEvaluator(sheets_data, default_sheet="Practice_Tasks")
    ws_tasks_f = wb_f["Practice_Tasks"]
    ws_tasks_v = wb_v["Practice_Tasks"]

    expected_formulas = {
        "XLS_T1": '=SUMIFS(Orders_Sample!N2:N121, Orders_Sample!D2:D121, "Completed")',
        "XLS_T2": '=COUNTIFS(Orders_Sample!D2:D121, "Completed", Orders_Sample!J2:J121, "Electronics", Orders_Sample!E2:E121, "West")',
        "XLS_T3": '=INDEX(Rate_Matrix!B2:D5, MATCH("East", Rate_Matrix!A2:A5, 0), MATCH("Enterprise", Rate_Matrix!B1:D1, 0))',
        "XLS_T4": '=XLOOKUP(104, Products_Lookup!A2:A51, Products_Lookup!B2:B51)',
    }

    results = []
    for row_idx in range(2, ws_tasks_f.max_row + 1):
        tid = ws_tasks_f.cell(row=row_idx, column=1).value
        if tid not in expected_formulas:
            continue
        user_cell = ws_tasks_f.cell(row=row_idx, column=3).value
        cached_val = ws_tasks_v.cell(row=row_idx, column=3).value
        expected_val = _norm_excel_val(ev.evaluate(expected_formulas[tid], current_sheet="Practice_Tasks"))
        if isinstance(user_cell, str) and user_cell.startswith("="):
            try:
                actual_val = _norm_excel_val(ev.evaluate(user_cell, current_sheet="Practice_Tasks"))
            except ExcelError as err:
                actual_val = err.code
        else:
            actual_val = _norm_excel_val(cached_val if cached_val is not None else user_cell)

        passed = isinstance(user_cell, str) and user_cell.startswith("=") and _excel_vals_equal(actual_val, expected_val)
        results.append({
            "task_id": tid,
            "formula": user_cell or "",
            "actual": actual_val,
            "expected": expected_val,
            "passed": passed,
        })

    return {"ok": True, "tasks": results}
