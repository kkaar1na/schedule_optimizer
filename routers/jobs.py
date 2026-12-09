from fastapi import APIRouter, HTTPException, status

from schemas import JobCreateResponse, JobStatusResponse, ScheduleRequest
from services.job_service import job_manager


router = APIRouter(tags=["jobs"])


@router.post(
    "/jobs",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=JobCreateResponse
)
def create_generation_job(request: ScheduleRequest):
    return job_manager.submit_generation(request)


@router.get("/jobs/{job_id}", response_model=JobStatusResponse)
def get_generation_job(job_id: str):
    job = job_manager.get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Задача не найдена")
    return job
