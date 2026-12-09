
from sqlalchemy import func, select

from db.session import SessionLocal

from db.models import (
    DatasetDB,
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
from models.lesson import (
    Lesson,
    get_lesson_allowed_teacher_ids,
    get_lesson_group_ids
)


def load_data_from_database():
    session = SessionLocal()

    try:
        teachers = [
            Teacher(
                id=item.id,
                name=item.name,
                available_slots={
                    tuple(slot) for slot in item.available_slots
                },
                subject_ids=set(item.subject_ids or [])
            )
            for item in session.query(TeacherDB).all()
        ]

        groups = [
            Group(
                id=item.id,
                name=item.name,
                students_count=item.students_count,
                program=item.program,
                course=item.course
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
                group_ids=list(item.group_ids) if item.group_ids else [item.group_id],
                teacher_id=item.teacher_id,
                allowed_teacher_ids=(
                    list(item.allowed_teacher_ids)
                    if item.allowed_teacher_ids
                    else [item.teacher_id]
                ),
                duration=item.duration,
                lesson_type=item.lesson_type,
                required_equipment=(
                    set(item.required_equipment)
                    if item.required_equipment is not None
                    else None
                )
            )
            for item in session.query(LessonDB).all()
        ]

        return teachers, groups, rooms, subjects, lessons

    finally:
        session.close()


def replace_input_data(teachers, groups, rooms, subjects, lessons):
    with SessionLocal.begin() as session:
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
                        list(slot) for slot in sorted(teacher.available_slots)
                    ],
                    subject_ids=sorted(teacher.subject_ids)
                )
            )

        for group in groups:
            session.add(
                GroupDB(
                    id=group.id,
                    name=group.name,
                    students_count=group.students_count,
                    program=group.program,
                    course=group.course
                )
            )

        for room in rooms:
            session.add(
                RoomDB(
                    id=room.id,
                    name=room.name,
                    capacity=room.capacity,
                    equipment=sorted(room.equipment)
                )
            )

        for subject in subjects:
            session.add(
                SubjectDB(
                    id=subject.id,
                    name=subject.name,
                    required_equipment=sorted(subject.required_equipment)
                )
            )

        for lesson in lessons:
            lesson_group_ids = get_lesson_group_ids(lesson)
            allowed_teacher_ids = get_lesson_allowed_teacher_ids(lesson)
            session.add(
                LessonDB(
                    id=lesson.id,
                    subject_id=lesson.subject_id,
                    group_id=lesson_group_ids[0],
                    group_ids=lesson_group_ids,
                    teacher_id=lesson.teacher_id,
                    allowed_teacher_ids=allowed_teacher_ids,
                    duration=lesson.duration,
                    lesson_type=lesson.lesson_type,
                    required_equipment=(
                        sorted(lesson.required_equipment)
                        if lesson.required_equipment is not None
                        else None
                    )
                )
            )


def _serialize_dataset(dataset: DatasetDB, include_texts: bool = False) -> dict:
    data = {
        "dataset_id": dataset.id,
        "name": dataset.name,
        "description": dataset.description,
        "is_active": dataset.is_active,
        "days_count": dataset.days_count,
        "slots_per_day": dataset.slots_per_day,
        "created_at": dataset.created_at
    }
    if include_texts:
        data.update({
            "groups_csv": dataset.groups_csv,
            "rooms_csv": dataset.rooms_csv,
            "teachers_csv": dataset.teachers_csv,
            "curriculum_txt": dataset.curriculum_txt
        })
    return data


def create_dataset(
    name: str,
    groups_csv: str,
    rooms_csv: str,
    teachers_csv: str,
    curriculum_txt: str,
    days_count: int = 5,
    slots_per_day: int = 6,
    description: str | None = None,
    activate: bool = True
) -> dict:
    with SessionLocal.begin() as session:
        if activate:
            session.query(DatasetDB).update({DatasetDB.is_active: False})
        dataset = DatasetDB(
            name=name,
            description=description,
            is_active=activate,
            groups_csv=groups_csv,
            rooms_csv=rooms_csv,
            teachers_csv=teachers_csv,
            curriculum_txt=curriculum_txt,
            days_count=days_count,
            slots_per_day=slots_per_day
        )
        session.add(dataset)
        session.flush()
        return _serialize_dataset(dataset)


def list_datasets() -> list[dict]:
    with SessionLocal() as session:
        rows = (
            session.query(DatasetDB)
            .order_by(DatasetDB.id.desc())
            .all()
        )
        return [_serialize_dataset(row) for row in rows]


def get_dataset(dataset_id: int, include_texts: bool = False) -> dict | None:
    with SessionLocal() as session:
        dataset = session.get(DatasetDB, dataset_id)
        if dataset is None:
            return None
        return _serialize_dataset(dataset, include_texts=include_texts)


def get_active_dataset() -> dict | None:
    with SessionLocal() as session:
        dataset = (
            session.query(DatasetDB)
            .filter(DatasetDB.is_active.is_(True))
            .order_by(DatasetDB.id.desc())
            .first()
        )
        if dataset is None:
            return None
        return _serialize_dataset(dataset)


def mark_dataset_active(dataset_id: int) -> dict | None:
    with SessionLocal.begin() as session:
        dataset = session.get(DatasetDB, dataset_id)
        if dataset is None:
            return None
        session.query(DatasetDB).update({DatasetDB.is_active: False})
        dataset.is_active = True
        session.flush()
        return _serialize_dataset(dataset)


def save_schedule(
    algorithm,
    status,
    schedule,
    metrics,
    name: str | None = None,
    comment: str | None = None,
    dataset_id: int | None = None
):
    with SessionLocal.begin() as session:
        resolved_dataset_id = dataset_id
        if resolved_dataset_id is None:
            active_ds = (
                session.query(DatasetDB)
                .filter(DatasetDB.is_active.is_(True))
                .order_by(DatasetDB.id.desc())
                .first()
            )
            if active_ds is not None:
                resolved_dataset_id = active_ds.id

        saved = ScheduleDB(
            dataset_id=resolved_dataset_id,
            name=name,
            comment=comment,
            algorithm=algorithm,
            status=status,
            schedule=schedule,
            metrics=metrics
        )
        session.add(saved)
        session.flush()
        schedule_id = saved.id

    return schedule_id


def _serialize_schedule(saved: ScheduleDB) -> dict:
    return {
        "schedule_id": saved.id,
        "dataset_id": saved.dataset_id,
        "name": saved.name,
        "comment": saved.comment,
        "algorithm": saved.algorithm,
        "status": saved.status,
        "schedule": saved.schedule,
        "metrics": saved.metrics,
        "created_at": saved.created_at
    }


def load_schedule(schedule_id):
    with SessionLocal() as session:
        saved = session.get(ScheduleDB, schedule_id)
        if saved is None:
            return None

        return _serialize_schedule(saved)


def update_schedule(
    schedule_id: int,
    name: str | None = None,
    comment: str | None = None,
    update_name: bool = False,
    update_comment: bool = False,
    schedule: list | None = None,
    metrics: dict | None = None
):
    with SessionLocal.begin() as session:
        saved = session.get(ScheduleDB, schedule_id)
        if saved is None:
            return None

        if update_name:
            saved.name = name
        if update_comment:
            saved.comment = comment
        if schedule is not None:
            saved.schedule = schedule
        if metrics is not None:
            saved.metrics = metrics
        session.flush()
        return _serialize_schedule(saved)


def delete_schedule(schedule_id: int) -> bool:
    with SessionLocal.begin() as session:
        saved = session.get(ScheduleDB, schedule_id)
        if saved is None:
            return False
        session.delete(saved)
        return True


def list_saved_schedules(limit, before_id, dataset_id: int | None = None):
    query = (
        select(
            ScheduleDB.id.label("schedule_id"),
            ScheduleDB.dataset_id,
            DatasetDB.name.label("dataset_name"),
            ScheduleDB.name,
            ScheduleDB.comment,
            ScheduleDB.algorithm,
            ScheduleDB.status,
            ScheduleDB.created_at,
            ScheduleDB.metrics["score"].as_integer().label("score"),
            ScheduleDB.metrics,
            func.jsonb_array_length(ScheduleDB.schedule).label("lesson_count")
        )
        .outerjoin(DatasetDB, ScheduleDB.dataset_id == DatasetDB.id)
        .order_by(ScheduleDB.id.desc())
        .limit(limit + 1)
    )
    if before_id is not None:
        query = query.where(ScheduleDB.id < before_id)
    if dataset_id is not None:
        query = query.where(ScheduleDB.dataset_id == dataset_id)

    with SessionLocal() as session:
        rows = session.execute(query).mappings().all()

    items = [dict(row) for row in rows[:limit]]
    return {
        "items": items,
        "next_before_id": items[-1]["schedule_id"] if len(rows) > limit else None
    }
