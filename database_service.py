
from database import SessionLocal

from db_models import (
    TeacherDB,
    GroupDB,
    RoomDB,
    SubjectDB,
    LessonDB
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
