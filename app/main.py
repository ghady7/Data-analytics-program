"""FastAPI backend for DataCraft 7-Day Data Analytics Mastery Bootcamp."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.curriculum import get_all_days, get_challenge_by_id, get_test_by_id
from app.curriculum.cheatsheets import get_cheatsheets
from app.data_generator import EXCEL_EXPORT_PATH, POWERBI_ZIP_PATH, ensure_data_ready
from app.database import (
    get_all_challenge_records,
    get_challenge_record,
    get_settings,
    get_test_attempts,
    init_db,
    record_hint_unlock,
    record_submission,
    reset_progress,
    save_draft_code,
    save_test_attempt,
    update_settings,
)
from app.engines.dax_engine import evaluate_dax_pivot, grade_dax
from app.engines.excel_engine import evaluate_excel_challenge, verify_uploaded_xlsx
from app.engines.python_engine import execute_python, grade_python
from app.engines.sql_engine import execute_sql, get_schema_info, grade_sql
from app.models import (
    DraftRequest,
    HintRequest,
    ResetProgressRequest,
    RunDaxRequest,
    RunExcelRequest,
    RunPythonRequest,
    RunSqlRequest,
    SettingsRequest,
    SubmitTestRequest,
)

STATIC_DIR = Path(__file__).resolve().parent / "static"


@asynccontextmanager
async def lifespan(app: FastAPI):
    ensure_data_ready()
    init_db()
    yield


app = FastAPI(title="DataCraft 7-Day Analytics Bootcamp", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


def _find_question_by_id(qid: str) -> dict[str, Any] | None:
    for day in get_all_days():
        t = day.get("test")
        if t:
            for q in t["questions"]:
                if q["id"] == qid:
                    return q
    return None


def _compute_progress_summary() -> dict[str, Any]:
    days = get_all_days()
    records = get_all_challenge_records()
    all_challenges = [ch for d in days for ch in d["challenges"]]
    total = len(all_challenges)
    completed = 0
    solo_count = 0
    hinted_count = 0
    solution_count = 0

    by_tool: dict[str, dict[str, int]] = {
        t: {"total": 0, "completed": 0, "solo": 0}
        for t in ("sql", "python", "excel", "dax")
    }

    for ch in all_challenges:
        tool = ch["tool"]
        by_tool[tool]["total"] += 1
        rec = records.get(ch["id"])
        if rec and rec["status"] == "completed":
            completed += 1
            by_tool[tool]["completed"] += 1
            ind = rec["best_independence"]
            if ind == "solo":
                solo_count += 1
                by_tool[tool]["solo"] += 1
            elif ind in ("hint1", "hint2"):
                hinted_count += 1
            else:
                solution_count += 1

    independence_score = round((solo_count / completed) * 100, 1) if completed > 0 else 100.0
    completion_pct = round((completed / total) * 100, 1) if total > 0 else 0.0

    # Weighted independence index across solved items (solo=1.0, hint1=0.75, hint2=0.5, solution=0.2)
    weighted_sum = solo_count * 1.0 + sum(
        0.75 if records[ch["id"]]["best_independence"] == "hint1"
        else (0.5 if records[ch["id"]]["best_independence"] == "hint2" else 0.2)
        for ch in all_challenges
        if ch["id"] in records and records[ch["id"]]["status"] == "completed" and records[ch["id"]]["best_independence"] != "solo"
    )
    weighted_independence = round((weighted_sum / completed) * 100, 1) if completed > 0 else 100.0

    attempts = get_test_attempts()
    best_by_test: dict[str, dict[str, Any]] = {}
    for att in attempts:
        tid = att["test_id"]
        if tid not in best_by_test or att["score_pct"] > best_by_test[tid]["score_pct"]:
            best_by_test[tid] = att

    return {
        "total_challenges": total,
        "completed_challenges": completed,
        "completion_pct": completion_pct,
        "solo_count": solo_count,
        "hinted_count": hinted_count,
        "solution_count": solution_count,
        "solo_pct": independence_score,
        "independence_score": weighted_independence,
        "by_tool": by_tool,
        "test_attempts": attempts[:20],
        "best_by_test": best_by_test,
    }


@app.get("/")
def serve_index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/curriculum")
def api_curriculum() -> dict[str, Any]:
    days = get_all_days()
    records = get_all_challenge_records()
    attempts = get_test_attempts()
    best_scores: dict[str, float] = {}
    for att in attempts:
        tid = att["test_id"]
        if tid not in best_scores or att["score_pct"] > best_scores[tid]:
            best_scores[tid] = att["score_pct"]

    safe_days = []
    for d in days:
        safe_challenges = []
        for ch in d["challenges"]:
            rec = records.get(ch["id"], {})
            safe_challenges.append({
                "id": ch["id"],
                "day": ch["day"],
                "order": ch["order"],
                "tool": ch["tool"],
                "category": ch["category"],
                "difficulty": ch["difficulty"],
                "title": ch["title"],
                "estimated_mins": ch["estimated_mins"],
                "status": rec.get("status", "not_started"),
                "best_independence": rec.get("best_independence", "none"),
                "max_hint_used": rec.get("max_hint_used", 0),
                "attempts": rec.get("attempts", 0),
            })

        test_meta = None
        if d.get("test"):
            t = d["test"]
            test_meta = {
                "id": t["id"],
                "title": t["title"],
                "duration_mins": t["duration_mins"],
                "pass_pct": t["pass_pct"],
                "description": t["description"],
                "question_count": len(t["questions"]),
                "best_score_pct": best_scores.get(t["id"]),
            }

        safe_days.append({
            "day": d["day"],
            "title": d["title"],
            "subtitle": d["subtitle"],
            "estimated_hours": d["estimated_hours"],
            "focus_tools": d["focus_tools"],
            "revision_brief": d["revision_brief"],
            "challenges": safe_challenges,
            "test": test_meta,
        })

    return {
        "days": safe_days,
        "summary": _compute_progress_summary(),
        "settings": get_settings(),
    }


@app.get("/api/challenge/{challenge_id}")
def api_get_challenge(challenge_id: str) -> dict[str, Any]:
    ch = get_challenge_by_id(challenge_id)
    if not ch:
        raise HTTPException(status_code=404, detail="Challenge not found")
    rec = get_challenge_record(challenge_id)
    max_hint = rec["max_hint_used"]
    is_done = rec["status"] == "completed"

    unlocked_hints = []
    for idx, h in enumerate(ch["hints"], start=1):
        unlocked_hints.append({
            "tier": idx,
            "unlocked": idx <= max_hint or is_done,
            "text": h if (idx <= max_hint or is_done) else None,
        })

    payload: dict[str, Any] = {
        "id": ch["id"],
        "day": ch["day"],
        "order": ch["order"],
        "tool": ch["tool"],
        "category": ch["category"],
        "difficulty": ch["difficulty"],
        "title": ch["title"],
        "estimated_mins": ch["estimated_mins"],
        "business_scenario": ch["business_scenario"],
        "instructions": ch["instructions"],
        "starter_code": ch["starter_code"],
        "saved_code": rec["last_code"] or ch["starter_code"],
        "progress": rec,
        "hints": unlocked_hints,
        "explanation": ch["explanation"] if is_done else None,
    }

    if ch["tool"] == "excel" and "excel_spec" in ch:
        spec = ch["excel_spec"]
        payload["excel_meta"] = {
            "sheets": spec["sheets"],
            "active_sheet": spec["active_sheet"],
            "mode": spec["mode"],
            "anchor_cell": spec["anchor_cell"],
            "target_cells": spec.get("target_cells", [spec["anchor_cell"]]),
        }

    if ch["tool"] == "dax" and "dax_spec" in ch:
        dspec = ch["dax_spec"]
        payload["dax_meta"] = {
            "primary_group_by": dspec["primary_group_by"],
            "primary_slicers": dspec.get("primary_slicers", {}),
        }

    return payload


@app.post("/api/challenge/{challenge_id}/hint")
def api_unlock_hint(challenge_id: str, req: HintRequest) -> dict[str, Any]:
    ch = get_challenge_by_id(challenge_id)
    if not ch:
        raise HTTPException(status_code=404, detail="Challenge not found")
    rec = record_hint_unlock(challenge_id, req.tier)
    return {
        "tier": req.tier,
        "text": ch["hints"][req.tier - 1],
        "progress": rec,
        "summary": _compute_progress_summary(),
    }


@app.post("/api/challenge/{challenge_id}/draft")
def api_save_draft(challenge_id: str, req: DraftRequest) -> dict[str, Any]:
    ch = get_challenge_by_id(challenge_id)
    if not ch:
        raise HTTPException(status_code=404, detail="Challenge not found")
    rec = save_draft_code(challenge_id, req.code)
    return {"ok": True, "progress": rec}


@app.get("/api/test/{test_id}")
def api_get_test(test_id: str) -> dict[str, Any]:
    t = get_test_by_id(test_id)
    if not t:
        raise HTTPException(status_code=404, detail="Test not found")
    safe_qs = []
    for q in t["questions"]:
        q_out: dict[str, Any] = {
            "id": q["id"],
            "tool": q["tool"],
            "title": q["title"],
            "prompt": q["prompt"],
            "starter_code": q["starter_code"],
        }
        if q["tool"] == "excel" and "excel_spec" in q:
            spec = q["excel_spec"]
            q_out["excel_meta"] = {
                "sheets": spec["sheets"],
                "active_sheet": spec["active_sheet"],
                "mode": spec["mode"],
                "anchor_cell": spec["anchor_cell"],
                "target_cells": spec.get("target_cells", [spec["anchor_cell"]]),
            }
        if q["tool"] == "dax" and "dax_spec" in q:
            dspec = q["dax_spec"]
            q_out["dax_meta"] = {
                "primary_group_by": dspec["primary_group_by"],
                "primary_slicers": dspec.get("primary_slicers", {}),
            }
        safe_qs.append(q_out)
    return {
        "id": t["id"],
        "title": t["title"],
        "duration_mins": t["duration_mins"],
        "pass_pct": t["pass_pct"],
        "description": t["description"],
        "questions": safe_qs,
        "attempts": get_test_attempts(test_id)[:10],
    }


@app.post("/api/run/sql")
def api_run_sql(req: RunSqlRequest) -> dict[str, Any]:
    if not req.submit or not req.challenge_id:
        res = execute_sql(req.code)
        res.pop("_all_rows", None)
        return {"mode": "run", "execution": res}

    ch = get_challenge_by_id(req.challenge_id)
    if not ch or ch["tool"] != "sql":
        raise HTTPException(status_code=404, detail="SQL challenge not found")

    grade = grade_sql(
        req.code,
        ch["reference_code"],
        order_sensitive=ch.get("order_sensitive", False),
        required_patterns=ch.get("required_patterns"),
    )
    rec = record_submission(ch["id"], req.code, grade["passed"])
    return {
        "mode": "submit",
        **grade,
        "explanation": ch["explanation"] if grade["passed"] else None,
        "progress": rec,
        "summary": _compute_progress_summary(),
    }


@app.post("/api/run/python")
def api_run_python(req: RunPythonRequest) -> dict[str, Any]:
    if not req.submit or not req.challenge_id:
        res = execute_python(req.code)
        res.pop("_raw_result", None)
        return {"mode": "run", "execution": res}

    ch = get_challenge_by_id(req.challenge_id)
    if not ch or ch["tool"] != "python":
        raise HTTPException(status_code=404, detail="Python challenge not found")

    grade = grade_python(
        req.code,
        ch["reference_code"],
        order_sensitive=ch.get("order_sensitive", False),
        forbid_patterns=ch.get("forbid_patterns"),
        required_patterns=ch.get("required_patterns"),
    )
    rec = record_submission(ch["id"], req.code, grade["passed"])
    return {
        "mode": "submit",
        **grade,
        "explanation": ch["explanation"] if grade["passed"] else None,
        "progress": rec,
        "summary": _compute_progress_summary(),
    }


@app.post("/api/run/excel")
def api_run_excel(req: RunExcelRequest) -> dict[str, Any]:
    item = get_challenge_by_id(req.challenge_id) or _find_question_by_id(req.challenge_id)
    if not item or item["tool"] != "excel":
        raise HTTPException(status_code=404, detail="Excel challenge not found")

    # Never allow grading submission directly on a test question outside /api/test/submit
    is_test_q = get_challenge_by_id(req.challenge_id) is None
    do_submit = req.submit and not is_test_q

    spec = dict(item["excel_spec"])
    spec["reference_formula"] = item["reference_code"]
    res = evaluate_excel_challenge(spec, req.formula, submit=do_submit)

    if do_submit:
        rec = record_submission(item["id"], req.formula, bool(res["passed"]))
        res["progress"] = rec
        res["summary"] = _compute_progress_summary()
        if res["passed"]:
            res["explanation"] = item.get("explanation")
    return res


@app.post("/api/run/dax")
def api_run_dax(req: RunDaxRequest) -> dict[str, Any]:
    item = get_challenge_by_id(req.challenge_id) or _find_question_by_id(req.challenge_id)
    if not item or item["tool"] != "dax":
        raise HTTPException(status_code=404, detail="DAX challenge not found")

    dspec = item["dax_spec"]
    is_test_q = get_challenge_by_id(req.challenge_id) is None
    do_submit = req.submit and not is_test_q

    gb = req.group_by or dspec["primary_group_by"]
    sl = req.slicers if req.slicers is not None else dspec.get("primary_slicers", {})

    if not do_submit:
        piv = evaluate_dax_pivot(req.formula, group_by=gb, slicers=sl)
        return {"mode": "run", "ok": piv["ok"], "error": piv["error"], "pivot": piv}

    grade = grade_dax(
        req.formula,
        item["reference_code"],
        primary_group_by=dspec["primary_group_by"],
        primary_slicers=dspec.get("primary_slicers", {}),
        test_contexts=dspec.get("test_contexts"),
        required_patterns=dspec.get("required_patterns"),
    )
    # Also compute pivot for the user's currently selected view if different
    if gb != dspec["primary_group_by"] or sl != dspec.get("primary_slicers", {}):
        grade["pivot"] = evaluate_dax_pivot(req.formula, group_by=gb, slicers=sl)

    rec = record_submission(item["id"], req.formula, grade["passed"])
    return {
        "mode": "submit",
        **grade,
        "explanation": item.get("explanation") if grade["passed"] else None,
        "progress": rec,
        "summary": _compute_progress_summary(),
    }


@app.post("/api/test/{test_id}/submit")
def api_submit_test(test_id: str, req: SubmitTestRequest) -> dict[str, Any]:
    test = get_test_by_id(test_id)
    if not test:
        raise HTTPException(status_code=404, detail="Test not found")

    ans_map = {a.question_id: a.answer for a in req.answers}
    details = []
    passed_count = 0

    for q in test["questions"]:
        ans = ans_map.get(q["id"], "").strip()
        tool = q["tool"]
        if not ans:
            passed = False
            feedback = "No answer submitted."
        elif tool == "sql":
            g = grade_sql(ans, q["reference_code"], order_sensitive=q.get("order_sensitive", False))
            passed = g["passed"]
            feedback = g["feedback"]
        elif tool == "python":
            g = grade_python(ans, q["reference_code"], order_sensitive=q.get("order_sensitive", False))
            passed = g["passed"]
            feedback = g["feedback"]
        elif tool == "excel":
            spec = dict(q["excel_spec"])
            spec["reference_formula"] = q["reference_code"]
            g = evaluate_excel_challenge(spec, ans, submit=True)
            passed = bool(g["passed"])
            feedback = g["feedback"]
        elif tool == "dax":
            dspec = q["dax_spec"]
            g = grade_dax(
                ans,
                q["reference_code"],
                primary_group_by=dspec["primary_group_by"],
                primary_slicers=dspec.get("primary_slicers", {}),
                test_contexts=dspec.get("test_contexts"),
            )
            passed = g["passed"]
            feedback = g["feedback"]
        else:
            passed = False
            feedback = "Unsupported tool."

        if passed:
            passed_count += 1
        details.append({
            "question_id": q["id"],
            "tool": tool,
            "title": q["title"],
            "passed": passed,
            "feedback": feedback,
            "user_answer": ans,
            "reference_solution": q["reference_code"],
        })

    total = len(test["questions"])
    score_pct = round((passed_count / total) * 100, 1) if total > 0 else 0.0
    attempt = save_test_attempt(test_id, score_pct, passed_count, total, req.duration_sec, details)
    return {
        **attempt,
        "pass_pct": test["pass_pct"],
        "passed_exam": score_pct >= test["pass_pct"],
        "summary": _compute_progress_summary(),
    }


@app.get("/api/schema")
def api_schema() -> dict[str, Any]:
    return get_schema_info()


@app.get("/api/cheatsheet")
def api_cheatsheet() -> dict[str, Any]:
    return get_cheatsheets()


@app.get("/api/progress/summary")
def api_progress_summary() -> dict[str, Any]:
    return _compute_progress_summary()


@app.post("/api/progress/reset")
def api_reset_progress(req: ResetProgressRequest) -> dict[str, Any]:
    reset_progress(req.challenge_id)
    return {"ok": True, "summary": _compute_progress_summary()}


@app.post("/api/settings")
def api_update_settings(req: SettingsRequest) -> dict[str, Any]:
    return update_settings(strict_no_paste=req.strict_no_paste, theme=req.theme)


@app.get("/api/exports/excel")
def api_download_excel() -> FileResponse:
    ensure_data_ready()
    return FileResponse(
        EXCEL_EXPORT_PATH,
        filename="novacart_excel_practice.xlsx",
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


@app.get("/api/exports/powerbi")
def api_download_powerbi() -> FileResponse:
    ensure_data_ready()
    return FileResponse(
        POWERBI_ZIP_PATH,
        filename="novacart_powerbi_bundle.zip",
        media_type="application/zip",
    )


@app.post("/api/exports/verify-excel")
async def api_verify_excel(file: UploadFile = File(...)) -> dict[str, Any]:
    data = await file.read()
    return verify_uploaded_xlsx(data)
