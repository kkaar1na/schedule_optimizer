
from database import SessionLocal
from db_models import TeacherDB, GroupDB, RoomDB, SubjectDB, LessonDB

from data.sample_data import (
    teachers,
    groups,
    rooms,
    subjects,
    lessons
)


def seed_database():
    session = SessionLocal()

    try:
        session.query(LessonDB).delete()
        session.query(TeacherDB).delete()
        session.query(GroupDB).delete()
        session.query(RoomDB).delete()
        session.query(SubjectDB).delete()

        for teacher in teachers:
            session.add(
                TeacherDB(
                    id=teacher.id,
                    name=teacher.name,
                    available_slots=[
                        list(slot) for slot in teacher.available_slots
                    ]
                )
            )

        for group in groups:
            session.add(
                GroupDB(
                    id=group.id,
                    name=group.name,
                    students_count=group.students_count
                )
            )

        for room in rooms:
            session.add(
                RoomDB(
                    id=room.id,
                    name=room.name,
                    capacity=room.capacity,
                    equipment=list(room.equipment)
                )
            )

        for subject in subjects:
            session.add(
                SubjectDB(
                    id=subject.id,
                    name=subject.name,
                    required_equipment=list(subject.required_equipment)
                )
            )

        for lesson in lessons:
            session.add(
                LessonDB(
                    id=lesson.id,
                    subject_id=lesson.subject_id,
                    group_id=lesson.group_id,
                    teacher_id=lesson.teacher_id,
                    duration=lesson.duration
                )
            )

        session.commit()

        print("Данные успешно загружены в PostgreSQL")

    except Exception:
        session.rollback()
        raise

    finally:
        session.close()


if __name__ == "__main__":
    seed_database()
