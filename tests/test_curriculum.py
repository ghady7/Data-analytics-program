"""100% Curriculum Verification: runs every challenge & exam reference solution through the real engines."""

from __future__ import annotations

import pytest

from app.curriculum import get_all_days
from app.engines.dax_engine import grade_dax
from app.engines.excel_engine import evaluate_excel_challenge
from app.engines.python_engine import grade_python
from app.engines.sql_engine import grade_sql


def _all_challenges():
    items = []
    for d in get_all_days():
        for ch in d["challenges"]:
            items.append(ch)
    return items


def _all_test_questions():
    items = []
    for d in get_all_days():
        t = d.get("test")
        if t:
            for q in t["questions"]:
                items.append((t["id"], q))
    return items


@pytest.mark.parametrize("ch", _all_challenges(), ids=lambda c: c["id"])
def test_curriculum_challenge_reference_passes_and_wrong_fails(ch):
    tool = ch["tool"]
    ref = ch["reference_code"]

    if tool == "sql":
        res = grade_sql(ref, ref, order_sensitive=ch.get("order_sensitive", False), required_patterns=ch.get("required_patterns"))
        assert res["passed"], f"{ch['id']} failed: {res['feedback']}"
        bad = grade_sql("SELECT 1 AS wrong_col", ref, order_sensitive=ch.get("order_sensitive", False))
        assert not bad["passed"]

    elif tool == "python":
        res = grade_python(
            ref,
            ref,
            order_sensitive=ch.get("order_sensitive", False),
            forbid_patterns=ch.get("forbid_patterns"),
            required_patterns=ch.get("required_patterns"),
        )
        assert res["passed"], f"{ch['id']} failed: {res['feedback']}"
        bad = grade_python("result = -999", ref, order_sensitive=ch.get("order_sensitive", False))
        assert not bad["passed"]

    elif tool == "excel":
        spec = dict(ch["excel_spec"])
        spec["reference_formula"] = ref
        res = evaluate_excel_challenge(spec, ref, submit=True)
        assert res["passed"], f"{ch['id']} failed: {res['feedback']}"
        bad = evaluate_excel_challenge(spec, "=123", submit=True)
        assert not bad["passed"]

    elif tool == "dax":
        dspec = ch["dax_spec"]
        res = grade_dax(
            ref,
            ref,
            primary_group_by=dspec["primary_group_by"],
            primary_slicers=dspec.get("primary_slicers", {}),
            test_contexts=dspec.get("test_contexts"),
            required_patterns=dspec.get("required_patterns"),
        )
        assert res["passed"], f"{ch['id']} failed: {res['feedback']}"
        bad = grade_dax("999", ref, primary_group_by=dspec["primary_group_by"], primary_slicers=dspec.get("primary_slicers", {}))
        assert not bad["passed"]


@pytest.mark.parametrize("test_and_q", _all_test_questions(), ids=lambda tq: f"{tq[0]}_{tq[1]['id']}")
def test_exam_question_reference_passes_and_wrong_fails(test_and_q):
    _, q = test_and_q
    tool = q["tool"]
    ref = q["reference_code"]

    if tool == "sql":
        res = grade_sql(ref, ref, order_sensitive=q.get("order_sensitive", False))
        assert res["passed"], f"{q['id']} failed: {res['feedback']}"
        bad = grade_sql("SELECT 0 AS nope", ref)
        assert not bad["passed"]

    elif tool == "python":
        res = grade_python(ref, ref, order_sensitive=q.get("order_sensitive", False))
        assert res["passed"], f"{q['id']} failed: {res['feedback']}"
        bad = grade_python("result = 0", ref)
        assert not bad["passed"]

    elif tool == "excel":
        spec = dict(q["excel_spec"])
        spec["reference_formula"] = ref
        res = evaluate_excel_challenge(spec, ref, submit=True)
        assert res["passed"], f"{q['id']} failed: {res['feedback']}"
        bad = evaluate_excel_challenge(spec, "=0", submit=True)
        assert not bad["passed"]

    elif tool == "dax":
        dspec = q["dax_spec"]
        res = grade_dax(
            ref,
            ref,
            primary_group_by=dspec["primary_group_by"],
            primary_slicers=dspec.get("primary_slicers", {}),
            test_contexts=dspec.get("test_contexts"),
        )
        assert res["passed"], f"{q['id']} failed: {res['feedback']}"
        bad = grade_dax("0", ref, primary_group_by=dspec["primary_group_by"], primary_slicers=dspec.get("primary_slicers", {}))
        assert not bad["passed"]
