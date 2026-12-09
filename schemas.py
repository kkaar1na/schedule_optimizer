from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from config import settings


AlgorithmName = Literal["greedy", "genetic", "cp_sat"]


class OptimizationParams(BaseModel):
    days_count: int = Field(default=settings.days_count, ge=1, le=7)
    slots_per_day: int = Field(default=settings.slots_per_day, ge=1, le=10)
    max_time_in_seconds: float = Field(default=60.0, ge=1.0, le=300.0)
    max_lessons_per_day: int | None = Field(default=5, ge=1, le=10)
    max_same_subject_per_day: int | None = Field(default=2, ge=1, le=6)
    weight_group_windows: int = Field(default=3, ge=0, le=20)
    weight_teacher_windows: int = Field(default=2, ge=0, le=20)
    weight_days_count: int = Field(default=1, ge=0, le=20)
    weight_single_lesson_day: int = Field(default=2, ge=0, le=20)
    weight_load_imbalance: int = Field(default=1, ge=0, le=20)
    weight_room_waste: int = Field(default=1, ge=0, le=20)


class ScheduleRequest(BaseModel):
    algorithm: AlgorithmName = "cp_sat"
    name: str | None = Field(default=None, max_length=150)
    comment: str | None = Field(default=None, max_length=500)
    params: OptimizationParams = Field(default_factory=OptimizationParams)


class InstituteImportRequest(BaseModel):
    groups_csv: str
    rooms_csv: str
    teachers_csv: str
    curriculum_txt: str
    dataset_name: str | None = Field(default=None, max_length=150)
    dataset_description: str | None = Field(default=None, max_length=500)
    params: OptimizationParams = Field(default_factory=OptimizationParams)


class ScheduleItemInput(BaseModel):
    lesson_id: int
    day: int = Field(ge=1, le=7)
    time_slot: int = Field(ge=1, le=10)
    room_id: int
    teacher_id: int | None = None


class ValidateScheduleRequest(BaseModel):
    items: list[ScheduleItemInput]
    params: OptimizationParams = Field(default_factory=OptimizationParams)


class UpdateScheduleRequest(BaseModel):
    name: str | None = Field(default=None, max_length=150)
    comment: str | None = Field(default=None, max_length=500)
    items: list[ScheduleItemInput] | None = None
    params: OptimizationParams = Field(default_factory=OptimizationParams)


class JobCreateResponse(BaseModel):
    job_id: str
    status: Literal["pending", "running", "completed", "failed"]
    algorithm: AlgorithmName
    created_at: datetime


class JobStatusResponse(BaseModel):
    job_id: str
    status: Literal["pending", "running", "completed", "failed"]
    algorithm: AlgorithmName
    progress: int = Field(ge=0, le=100)
    message: str
    created_at: datetime
    finished_at: datetime | None = None
    result: dict[str, Any] | None = None
    error: str | None = None
