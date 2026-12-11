"""Curriculum registry assembling Days 1–7, challenges, and timed tests."""

from __future__ import annotations

from functools import lru_cache
from typing import Any

from app.curriculum.day1_revision import get_day1
from app.curriculum.day2_sql import get_day2
from app.curriculum.day3_python import get_day3
from app.curriculum.day4_excel import get_day4
from app.curriculum.day5_dax import get_day5
from app.curriculum.day6_synthesis import get_day6
from app.curriculum.day7_exam import get_day7


@lru_cache(maxsize=1)
def get_all_days() -> list[dict[str, Any]]:
    return [
        get_day1(),
        get_day2(),
        get_day3(),
        get_day4(),
        get_day5(),
        get_day6(),
        get_day7(),
    ]


def get_challenge_by_id(challenge_id: str) -> dict[str, Any] | None:
    for day in get_all_days():
        for ch in day["challenges"]:
            if ch["id"] == challenge_id:
                return ch
    return None


def get_test_by_id(test_id: str) -> dict[str, Any] | None:
    for day in get_all_days():
        t = day.get("test")
        if t and t["id"] == test_id:
            return t
    return None


def get_test_question(test_id: str, question_id: str) -> dict[str, Any] | None:
    test = get_test_by_id(test_id)
    if not test:
        return None
    for q in test["questions"]:
        if q["id"] == question_id:
            return q
    return None
