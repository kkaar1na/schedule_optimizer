
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Literal

from database_service import load_data_from_database

from optimizer.greedy import GreedyOptimizer
from optimizer.genetic import GeneticOptimizer
from optimizer.cp_sat import CPSATOptimizer
from optimizer.validator import validate_schedule
from optimizer.evaluator import evaluate_schedule


DAYS_COUNT = 5
SLOTS_PER_DAY = 6


app = FastAPI(
    title="University Schedule Optimizer",
    description="Система автоматического составления расписания",
    version="1.0.0"
)


class ScheduleRequest(BaseModel):
    algorithm: Literal["greedy", "genetic", "cp_sat"] = "cp_sat"


@app.get("/")
def home():
    return {
        "message": "University Schedule Optimizer API",
        "status": "работает",
        "docs": "/docs"
    }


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

    schedule_result = [
        {
            "lesson_id": item.lesson_id,
            "day": item.day + 1,
            "time_slot": item.time_slot + 1,
            "room_id": item.room_id
        }
        for item in schedule
    ]

    return {
        "algorithm": algorithm,
        "status": status,
        "schedule": schedule_result,
        "metrics": metrics
    }
