"""Pydantic request and response models for the bootcamp API."""

from typing import Any, Literal
from pydantic import BaseModel, Field


ToolType = Literal["sql", "python", "excel", "dax"]


class RunSqlRequest(BaseModel):
    challenge_id: str | None = None
    code: str = Field(..., min_length=1)
    submit: bool = False


class RunPythonRequest(BaseModel):
    challenge_id: str | None = None
    code: str = Field(..., min_length=1)
    submit: bool = False


class RunExcelRequest(BaseModel):
    challenge_id: str
    formula: str = Field(..., min_length=1)
    submit: bool = False


class RunDaxRequest(BaseModel):
    challenge_id: str
    formula: str = Field(..., min_length=1)
    group_by: str | None = None
    slicers: dict[str, list[Any]] | None = None
    submit: bool = False


class HintRequest(BaseModel):
    tier: int = Field(..., ge=1, le=3)


class DraftRequest(BaseModel):
    code: str


class TestAnswerItem(BaseModel):
    question_id: str
    answer: str = ""


class SubmitTestRequest(BaseModel):
    duration_sec: int = Field(default=0, ge=0)
    answers: list[TestAnswerItem]


class SettingsRequest(BaseModel):
    strict_no_paste: bool | None = None
    theme: Literal["dark", "light"] | None = None


class ResetProgressRequest(BaseModel):
    challenge_id: str | None = None
