
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from database_service import (
    list_saved_schedules, load_data_from_database, load_schedule, save_schedule
)

from optimizer.greedy import GreedyOptimizer
from optimizer.genetic import GeneticOptimizer
from optimizer.cp_sat import CPSATOptimizer
from optimizer.validator import validate_schedule
from optimizer.evaluator import evaluate_schedule


DAYS_COUNT = 5
SLOTS_PER_DAY = 6
PROJECT_DIR = Path(__file__).resolve().parent
STATIC_DIR = PROJECT_DIR / "static"


app = FastAPI(
    title="University Schedule Optimizer",
    description="Система автоматического составления расписания",
    version="1.0.0"
)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


class ScheduleRequest(BaseModel):
    algorithm: Literal["greedy", "genetic", "cp_sat"] = "cp_sat"


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(STATIC_DIR / "index.html", media_type="text/html")


@app.get("/experiment-graphs/{metric}.png", include_in_schema=False)
def experiment_graph(metric: Literal["quality", "time"]):
    path = PROJECT_DIR / f"{metric}_comparison.png"
    if not path.is_file():
        raise HTTPException(status_code=404, detail="График ещё не построен")
    return FileResponse(path, media_type="image/png")


@app.get("/data")
def get_data():
    try:
        teachers, groups, rooms, subjects, lessons = load_data_from_database()
    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"Ошибка получения данных из базы: {str(error)}"
        )

    return {
        "teachers": [
            {
                "id": teacher.id,
                "name": teacher.name,
                "available_slots": [
                    {"day": day, "time_slot": slot}
                    for day, slot in sorted(teacher.available_slots)
                ]
            }
            for teacher in teachers
        ],
        "groups": [
            {
                "id": group.id,
                "name": group.name,
                "students_count": group.students_count
            }
            for group in groups
        ],
        "rooms": [
            {
                "id": room.id,
                "name": room.name,
                "capacity": room.capacity,
                "equipment": sorted(room.equipment)
            }
            for room in rooms
        ],
        "subjects": [
            {
                "id": subject.id,
                "name": subject.name,
                "required_equipment": sorted(subject.required_equipment)
            }
            for subject in subjects
        ],
        "lessons": [
            {
                "id": lesson.id,
                "subject_id": lesson.subject_id,
                "group_id": lesson.group_id,
                "teacher_id": lesson.teacher_id,
                "duration": lesson.duration
            }
            for lesson in lessons
        ],
        "days_count": DAYS_COUNT,
        "slots_per_day": SLOTS_PER_DAY
    }


@app.post("/generate")
def generate_schedule(request: ScheduleRequest):
    try:
        teachers, groups, rooms, subjects, lessons = load_data_from_database()
    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"Ошибка получения данных из базы: {str(error)}"
        )

    if not lessons:
        raise HTTPException(
            status_code=422,
            detail="В базе данных нет занятий"
        )

    algorithm = request.algorithm

    if algorithm == "greedy":
        optimizer = GreedyOptimizer(
            teachers,
            groups,
            rooms,
            subjects,
            lessons,
            DAYS_COUNT,
            SLOTS_PER_DAY
        )

        schedule, unassigned = optimizer.optimize()

        if unassigned:
            raise HTTPException(
                status_code=422,
                detail={
                    "message": "Не удалось назначить все занятия",
                    "unassigned": unassigned
                }
            )

        status = "SUCCESS"

    elif algorithm == "genetic":
        optimizer = GeneticOptimizer(
            teachers,
            groups,
            rooms,
            subjects,
            lessons,
            DAYS_COUNT,
            SLOTS_PER_DAY,
            population_size=50,
            generations=100,
            mutation_rate=0.1
        )

        schedule, score = optimizer.optimize()
        status = "SUCCESS"

    else:
        optimizer = CPSATOptimizer(
            teachers,
            groups,
            rooms,
            subjects,
            lessons,
            DAYS_COUNT,
            SLOTS_PER_DAY
        )

        schedule, status, score = optimizer.optimize()
        status = str(status)

    if schedule is None:
        raise HTTPException(
            status_code=422,
            detail="Не удалось построить расписание"
        )

    errors = validate_schedule(
        schedule,
        lessons,
        teachers,
        groups,
        rooms,
        subjects,
        DAYS_COUNT,
        SLOTS_PER_DAY
    )

    if errors:
        raise HTTPException(
            status_code=422,
            detail={
                "message": "Расписание содержит ошибки",
                "errors": errors
            }
        )

    metrics = evaluate_schedule(schedule, lessons)
    lessons_by_id = {lesson.id: lesson for lesson in lessons}
    subject_names = {subject.id: subject.name for subject in subjects}
    teacher_names = {teacher.id: teacher.name for teacher in teachers}
    group_names = {group.id: group.name for group in groups}
    room_names = {room.id: room.name for room in rooms}
    ordered_schedule = sorted(
        schedule, key=lambda item: (item.day, item.time_slot, item.lesson_id)
    )
    schedule_result = []
    for item in ordered_schedule:
        lesson = lessons_by_id[item.lesson_id]
        schedule_result.append({
            "lesson_id": item.lesson_id,
            "day": item.day + 1,
            "time_slot": item.time_slot + 1,
            "room_id": item.room_id,
            "subject": subject_names[lesson.subject_id],
            "teacher": teacher_names[lesson.teacher_id],
            "group_id": lesson.group_id,
            "group": group_names[lesson.group_id],
            "room": room_names[item.room_id],
            "duration": lesson.duration
        })

    schedule_id = save_schedule(algorithm, status, schedule_result, metrics)
    return {
        "schedule_id": schedule_id,
        "algorithm": algorithm,
        "status": status,
        "schedule": schedule_result,
        "metrics": metrics
    }


@app.get("/schedules")
def get_schedules(
    limit: int = Query(default=10, ge=1, le=50),
    before_id: int | None = Query(default=None, ge=1, le=2147483647)
):
    return list_saved_schedules(limit, before_id)


@app.get("/schedules/{schedule_id}")
def get_schedule(schedule_id: int):
    saved_schedule = load_schedule(schedule_id)
    if saved_schedule is None:
        raise HTTPException(status_code=404, detail="Расписание не найдено")
    return saved_schedule
