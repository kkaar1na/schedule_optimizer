
from sqlalchemy import func, select

from database import SessionLocal

from db_models import (
    TeacherDB,
    GroupDB,
    RoomDB,
    SubjectDB,
    LessonDB,
    ScheduleDB
)

from models.teacher import Teacher
from models.group import Group
from models.room import Room
from models.subject import Subject
from models.lesson import Lesson


def load_data_from_database():
    session = SessionLocal()

    try:
        teachers = [
            Teacher(
                id=item.id,
                name=item.name,
                available_slots={
                    tuple(slot) for slot in item.available_slots
                }
            )
            for item in session.query(TeacherDB).all()
        ]

        groups = [
            Group(
                id=item.id,
                name=item.name,
                students_count=item.students_count
            )
            for item in session.query(GroupDB).all()
        ]

        rooms = [
            Room(
                id=item.id,
                name=item.name,
                capacity=item.capacity,
                equipment=set(item.equipment)
            )
            for item in session.query(RoomDB).all()
        ]

        subjects = [
            Subject(
                id=item.id,
                name=item.name,
                required_equipment=set(item.required_equipment)
            )
            for item in session.query(SubjectDB).all()
        ]

        lessons = [
            Lesson(
                id=item.id,
                subject_id=item.subject_id,
                group_id=item.group_id,
                teacher_id=item.teacher_id,
                duration=item.duration
            )
            for item in session.query(LessonDB).all()
        ]

        return teachers, groups, rooms, subjects, lessons

    finally:
        session.close()


def save_schedule(algorithm, status, schedule, metrics):
    with SessionLocal.begin() as session:
        saved = ScheduleDB(
            algorithm=algorithm, status=status, schedule=schedule, metrics=metrics
        )
        session.add(saved)
        session.flush()
        schedule_id = saved.id

    return schedule_id


def load_schedule(schedule_id):
    with SessionLocal() as session:
        saved = session.get(ScheduleDB, schedule_id)
        if saved is None:
            return None

        return {
            "schedule_id": saved.id,
            "algorithm": saved.algorithm,
            "status": saved.status,
            "schedule": saved.schedule,
            "metrics": saved.metrics,
            "created_at": saved.created_at
        }


def list_saved_schedules(limit, before_id):
    query = select(
        ScheduleDB.id.label("schedule_id"),
        ScheduleDB.algorithm,
        ScheduleDB.status,
        ScheduleDB.created_at,
        ScheduleDB.metrics["score"].as_integer().label("score"),
        func.jsonb_array_length(ScheduleDB.schedule).label("lesson_count")
    ).order_by(ScheduleDB.id.desc()).limit(limit + 1)
    if before_id is not None:
        query = query.where(ScheduleDB.id < before_id)

    with SessionLocal() as session:
        rows = session.execute(query).mappings().all()

    items = [dict(row) for row in rows[:limit]]
    return {
        "items": items,
        "next_before_id": items[-1]["schedule_id"] if len(rows) > limit else None
    }
