from datetime import datetime
import logging

from fastapi import APIRouter, HTTPException

from config import settings
from data.institute_loader import (
    InstituteDataError,
    load_institute_data_from_texts
)
from db.repository import (
    create_dataset,
    get_active_dataset,
    get_dataset,
    list_datasets,
    load_data_from_database,
    mark_dataset_active,
    replace_input_data
)
from models.lesson import get_lesson_allowed_teacher_ids, get_lesson_group_ids
from schemas import InstituteImportRequest


logger = logging.getLogger(__name__)
router = APIRouter(tags=["data"])


@router.get("/data")
def get_data():
    try:
        teachers, groups, rooms, subjects, lessons = load_data_from_database()
        active_dataset = get_active_dataset()
    except Exception:
        logger.exception("Ошибка получения данных из базы")
        raise HTTPException(
            status_code=500,
            detail="Внутренняя ошибка сервера при получении данных"
        )

    return {
        "active_dataset": active_dataset,
        "teachers": [
            {
                "id": teacher.id,
                "name": teacher.name,
                "available_slots": [
                    {"day": day, "time_slot": slot}
                    for day, slot in sorted(teacher.available_slots)
                ],
                "subject_ids": sorted(teacher.subject_ids)
            }
            for teacher in teachers
        ],
        "groups": [
            {
                "id": group.id,
                "name": group.name,
                "students_count": group.students_count,
                "program": group.program,
                "course": group.course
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
                "group_ids": get_lesson_group_ids(lesson),
                "teacher_id": lesson.teacher_id,
                "allowed_teacher_ids": get_lesson_allowed_teacher_ids(lesson),
                "duration": lesson.duration,
                "lesson_type": lesson.lesson_type,
                "required_equipment": (
                    sorted(lesson.required_equipment)
                    if lesson.required_equipment is not None
                    else None
                )
            }
            for lesson in lessons
        ],
        "days_count": active_dataset["days_count"] if active_dataset else settings.days_count,
        "slots_per_day": active_dataset["slots_per_day"] if active_dataset else settings.slots_per_day
    }


@router.get("/data/template")
def get_data_template():
    try:
        return {
            "groups_csv": (settings.institute_data_dir / "groups.csv").read_text(encoding="utf-8-sig"),
            "rooms_csv": (settings.institute_data_dir / "rooms.csv").read_text(encoding="utf-8-sig"),
            "teachers_csv": (settings.institute_data_dir / "teachers.csv").read_text(encoding="utf-8-sig"),
            "curriculum_txt": (settings.institute_data_dir / "curriculum.txt").read_text(encoding="utf-8-sig")
        }
    except OSError:
        logger.exception("Не удалось прочитать шаблон данных")
        raise HTTPException(
            status_code=500,
            detail="Не удалось прочитать шаблон данных"
        )


@router.post("/data/import")
def import_data(request: InstituteImportRequest):
    try:
        teachers, groups, rooms, subjects, lessons = load_institute_data_from_texts(
            request.groups_csv,
            request.rooms_csv,
            request.teachers_csv,
            request.curriculum_txt,
            days_count=request.params.days_count,
            slots_per_day=request.params.slots_per_day
        )
    except InstituteDataError as error:
        raise HTTPException(status_code=422, detail=str(error))

    dataset_name = (
        request.dataset_name.strip()
        if isinstance(request.dataset_name, str) and request.dataset_name.strip()
        else f"Сценарий {datetime.now().strftime('%d.%m.%Y %H:%M')}"
    )
    dataset_desc = (
        request.dataset_description.strip()
        if isinstance(request.dataset_description, str) and request.dataset_description.strip()
        else None
    )

    try:
        replace_input_data(teachers, groups, rooms, subjects, lessons)
        dataset = create_dataset(
            name=dataset_name,
            description=dataset_desc,
            groups_csv=request.groups_csv,
            rooms_csv=request.rooms_csv,
            teachers_csv=request.teachers_csv,
            curriculum_txt=request.curriculum_txt,
            days_count=request.params.days_count,
            slots_per_day=request.params.slots_per_day,
            activate=True
        )
    except Exception:
        logger.exception("Ошибка сохранения данных в базу")
        raise HTTPException(
            status_code=500,
            detail="Внутренняя ошибка сервера при сохранении данных"
        )

    return {
        "dataset": dataset,
        "imported": {
            "groups": len(groups),
            "teachers": len(teachers),
            "rooms": len(rooms),
            "subjects": len(subjects),
            "lessons": len(lessons)
        }
    }


@router.get("/datasets")
def get_datasets():
    try:
        return {"items": list_datasets()}
    except Exception:
        logger.exception("Ошибка получения списка сценариев")
        raise HTTPException(
            status_code=500,
            detail="Внутренняя ошибка сервера при получении сценариев"
        )


@router.post("/datasets/{dataset_id}/activate")
def activate_dataset(dataset_id: int):
    dataset = get_dataset(dataset_id, include_texts=True)
    if dataset is None:
        raise HTTPException(status_code=404, detail="Сценарий не найден")

    try:
        teachers, groups, rooms, subjects, lessons = load_institute_data_from_texts(
            dataset["groups_csv"],
            dataset["rooms_csv"],
            dataset["teachers_csv"],
            dataset["curriculum_txt"],
            days_count=dataset["days_count"],
            slots_per_day=dataset["slots_per_day"]
        )
    except InstituteDataError as error:
        raise HTTPException(status_code=422, detail=str(error))

    try:
        replace_input_data(teachers, groups, rooms, subjects, lessons)
        activated = mark_dataset_active(dataset_id)
    except Exception:
        logger.exception("Ошибка активации сценария %s", dataset_id)
        raise HTTPException(
            status_code=500,
            detail="Внутренняя ошибка сервера при переключении сценария"
        )

    return {
        "dataset": activated,
        "imported": {
            "groups": len(groups),
            "teachers": len(teachers),
            "rooms": len(rooms),
            "subjects": len(subjects),
            "lessons": len(lessons)
        }
    }
