from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import logging
import threading
import uuid

from fastapi import HTTPException

from config import settings
from db.repository import load_data_from_database
from schemas import ScheduleRequest
from services.schedule_service import run_and_save_schedule


logger = logging.getLogger(__name__)


class JobManager:
    def __init__(self, max_workers: int = 2):
        self._executor = ThreadPoolExecutor(
            max_workers=max_workers,
            thread_name_prefix="schedule-job"
        )
        self._lock = threading.Lock()
        self._jobs: dict[str, dict] = {}

    def submit_generation(self, request: ScheduleRequest) -> dict:
        job_id = uuid.uuid4().hex
        now = datetime.now(timezone.utc)
        job_record = {
            "job_id": job_id,
            "status": "pending",
            "algorithm": request.algorithm,
            "progress": 0,
            "message": "Задача поставлена в очередь",
            "created_at": now,
            "finished_at": None,
            "result": None,
            "error": None
        }
        with self._lock:
            self._jobs[job_id] = job_record

        self._executor.submit(self._run_job, job_id, request)
        return {
            "job_id": job_id,
            "status": "pending",
            "algorithm": request.algorithm,
            "created_at": now
        }

    def _update(self, job_id: str, **fields):
        with self._lock:
            if job_id in self._jobs:
                self._jobs[job_id].update(fields)

    def _update_progress(self, job_id: str, progress: int, message: str | None = None):
        clamped = max(0, min(99, int(progress)))
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None:
                return
            current = int(job.get("progress", 0))
            if clamped > current:
                job["progress"] = clamped
            if message:
                job["message"] = message

    def _run_job(self, job_id: str, request: ScheduleRequest):
        self._update(
            job_id,
            status="running",
            progress=5,
            message="Загружаем данные из базы…"
        )
        try:
            teachers, groups, rooms, subjects, lessons = load_data_from_database()
        except Exception:
            logger.exception("Ошибка загрузки данных в фоновой задаче %s", job_id)
            self._update(
                job_id,
                status="failed",
                progress=100,
                message="Ошибка загрузки данных",
                error="Внутренняя ошибка сервера при получении данных",
                finished_at=datetime.now(timezone.utc)
            )
            return

        self._update(
            job_id,
            progress=10,
            message=f"Выполняется оптимизация ({request.algorithm})…"
        )
        try:
            result = run_and_save_schedule(
                request.algorithm,
                teachers,
                groups,
                rooms,
                subjects,
                lessons,
                params=request.params,
                name=request.name,
                comment=request.comment,
                progress_callback=lambda pct, msg=None: self._update_progress(
                    job_id, pct, msg
                )
            )
        except HTTPException as exc:
            detail = exc.detail
            error_text = (
                detail["message"]
                if isinstance(detail, dict) and "message" in detail
                else str(detail)
            )
            self._update(
                job_id,
                status="failed",
                progress=100,
                message="Не удалось составить расписание",
                error=error_text,
                finished_at=datetime.now(timezone.utc)
            )
            return
        except Exception:
            logger.exception("Ошибка оптимизации в фоновой задаче %s", job_id)
            self._update(
                job_id,
                status="failed",
                progress=100,
                message="Внутренняя ошибка расчёта",
                error="Внутренняя ошибка сервера при составлении расписания",
                finished_at=datetime.now(timezone.utc)
            )
            return

        self._update(
            job_id,
            status="completed",
            progress=100,
            message="Расписание сформировано и сохранено",
            result=result,
            finished_at=datetime.now(timezone.utc)
        )

    def get_job(self, job_id: str) -> dict | None:
        with self._lock:
            job = self._jobs.get(job_id)
            return dict(job) if job is not None else None


job_manager = JobManager(max_workers=settings.job_workers)
