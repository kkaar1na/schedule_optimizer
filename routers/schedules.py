import logging

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import Response

from db.repository import (
    delete_schedule,
    list_saved_schedules,
    load_data_from_database,
    load_schedule,
    update_schedule
)
from services.export_service import export_schedule_xlsx
from optimizer.evaluator import evaluate_schedule
from optimizer.validator import validate_schedule
from schemas import (
    UpdateScheduleRequest,
    ValidateScheduleRequest
)
from services.schedule_service import (
    build_schedule_result,
    convert_item_inputs,
    extract_weights_and_constraints,
    filter_schedule_items
)


logger = logging.getLogger(__name__)
router = APIRouter(tags=["schedules"])


@router.post("/validate")
def validate_manual_schedule(request: ValidateScheduleRequest):
    try:
        teachers, groups, rooms, subjects, lessons = load_data_from_database()
    except Exception:
        logger.exception("Ошибка получения данных из базы")
        raise HTTPException(
            status_code=500,
            detail="Внутренняя ошибка сервера при получении данных"
        )

    weights, constraints = extract_weights_and_constraints(request.params)
    schedule_items = convert_item_inputs(request.items)

    errors = validate_schedule(
        schedule_items,
        lessons,
        teachers,
        groups,
        rooms,
        subjects,
        request.params.days_count,
        request.params.slots_per_day,
        constraints=constraints
    )

    known_lesson_ids = {lesson.id for lesson in lessons}
    valid_for_metrics = [
        item for item in schedule_items if item.lesson_id in known_lesson_ids
    ]
    metrics = evaluate_schedule(
        valid_for_metrics,
        lessons,
        weights=weights,
        rooms=rooms,
        groups=groups
    )
    schedule_result = build_schedule_result(
        schedule_items, teachers, groups, rooms, subjects, lessons
    )
    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "metrics": metrics,
        "schedule": schedule_result
    }


@router.get("/schedules")
def get_schedules(
    limit: int = Query(default=10, ge=1, le=50),
    before_id: int | None = Query(default=None, ge=1, le=2147483647),
    dataset_id: int | None = Query(default=None, ge=1)
):
    return list_saved_schedules(limit, before_id, dataset_id=dataset_id)


@router.get("/schedules/compare")
def compare_schedules(
    first_id: int = Query(ge=1),
    second_id: int = Query(ge=1)
):
    first = load_schedule(first_id)
    second = load_schedule(second_id)
    if first is None or second is None:
        raise HTTPException(
            status_code=404,
            detail="Одно или оба расписания не найдены"
        )

    metric_keys = [
        "score",
        "group_windows",
        "teacher_windows",
        "days_count",
        "single_lesson_days",
        "load_imbalance",
        "room_waste"
    ]
    deltas = {}
    for key in metric_keys:
        v1 = first["metrics"].get(key)
        v2 = second["metrics"].get(key)
        if isinstance(v1, (int, float)) and isinstance(v2, (int, float)):
            deltas[key] = v2 - v1
        else:
            deltas[key] = None

    return {
        "first": {
            "schedule_id": first["schedule_id"],
            "dataset_id": first.get("dataset_id"),
            "name": first["name"],
            "comment": first["comment"],
            "algorithm": first["algorithm"],
            "created_at": first["created_at"],
            "lesson_count": len(first["schedule"]),
            "metrics": first["metrics"]
        },
        "second": {
            "schedule_id": second["schedule_id"],
            "dataset_id": second.get("dataset_id"),
            "name": second["name"],
            "comment": second["comment"],
            "algorithm": second["algorithm"],
            "created_at": second["created_at"],
            "lesson_count": len(second["schedule"]),
            "metrics": second["metrics"]
        },
        "deltas": deltas
    }


@router.get("/schedules/{schedule_id}")
def get_schedule(schedule_id: int):
    saved_schedule = load_schedule(schedule_id)
    if saved_schedule is None:
        raise HTTPException(status_code=404, detail="Расписание не найдено")
    return saved_schedule


@router.patch("/schedules/{schedule_id}")
def patch_schedule(schedule_id: int, request: UpdateScheduleRequest):
    existing = load_schedule(schedule_id)
    if existing is None:
        raise HTTPException(status_code=404, detail="Расписание не найдено")

    update_name = "name" in request.model_fields_set
    update_comment = "comment" in request.model_fields_set
    clean_name = (
        request.name.strip()
        if isinstance(request.name, str) and request.name.strip()
        else None
    )
    clean_comment = (
        request.comment.strip()
        if isinstance(request.comment, str) and request.comment.strip()
        else None
    )

    new_schedule = None
    new_metrics = None
    if request.items is not None:
        try:
            teachers, groups, rooms, subjects, lessons = load_data_from_database()
        except Exception:
            logger.exception("Ошибка получения данных из базы")
            raise HTTPException(
                status_code=500,
                detail="Внутренняя ошибка сервера при получении данных"
            )

        weights, constraints = extract_weights_and_constraints(request.params)
        schedule_items = convert_item_inputs(request.items)
        errors = validate_schedule(
            schedule_items,
            lessons,
            teachers,
            groups,
            rooms,
            subjects,
            request.params.days_count,
            request.params.slots_per_day,
            constraints=constraints
        )
        if errors:
            raise HTTPException(
                status_code=422,
                detail={
                    "message": "Изменённое расписание содержит конфликты",
                    "errors": errors
                }
            )
        new_metrics = evaluate_schedule(
            schedule_items,
            lessons,
            weights=weights,
            rooms=rooms,
            groups=groups
        )
        new_schedule = build_schedule_result(
            schedule_items, teachers, groups, rooms, subjects, lessons
        )

    updated = update_schedule(
        schedule_id,
        name=clean_name,
        comment=clean_comment,
        update_name=update_name,
        update_comment=update_comment,
        schedule=new_schedule,
        metrics=new_metrics
    )
    if updated is None:
        raise HTTPException(status_code=404, detail="Расписание не найдено")
    return updated


@router.delete("/schedules/{schedule_id}")
def remove_schedule(schedule_id: int):
    deleted = delete_schedule(schedule_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Расписание не найдено")
    return {"deleted": True, "schedule_id": schedule_id}


@router.get("/schedules/{schedule_id}/export.xlsx")
def export_schedule_to_xlsx(
    schedule_id: int,
    group_id: int | None = Query(default=None),
    teacher_id: int | None = Query(default=None),
    room_id: int | None = Query(default=None),
    day: int | None = Query(default=None, ge=1, le=7),
    q: str | None = Query(default=None),
    program: str | None = Query(default=None),
    course: int | None = Query(default=None, ge=1)
):
    saved_schedule = load_schedule(schedule_id)
    if saved_schedule is None:
        raise HTTPException(status_code=404, detail="Расписание не найдено")

    items = filter_schedule_items(
        saved_schedule["schedule"],
        group_id,
        teacher_id,
        room_id,
        day,
        q,
        program=program,
        course=course
    )
    title = saved_schedule.get("name") or f"Расписание {schedule_id}"
    payload = export_schedule_xlsx(items, title=title)
    return Response(
        content=payload,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": f'attachment; filename="schedule_{schedule_id}.xlsx"'
        }
    )
