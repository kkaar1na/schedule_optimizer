from collections.abc import Callable

from fastapi import HTTPException

from db.repository import get_active_dataset, save_schedule
from models.lesson import get_lesson_group_ids
from models.schedule import ScheduleItem, get_item_teacher_id
from optimizer.base import create_optimizer
from optimizer.config import ObjectiveWeights, PedagogicalConstraints
from optimizer.evaluator import evaluate_schedule
from optimizer.validator import validate_schedule
from schemas import OptimizationParams, ScheduleItemInput


def extract_weights_and_constraints(
    params: OptimizationParams
) -> tuple[ObjectiveWeights, PedagogicalConstraints]:
    weights = ObjectiveWeights(
        group_windows=params.weight_group_windows,
        teacher_windows=params.weight_teacher_windows,
        days_count=params.weight_days_count,
        single_lesson_day=params.weight_single_lesson_day,
        load_imbalance=params.weight_load_imbalance,
        room_waste=params.weight_room_waste
    )
    constraints = PedagogicalConstraints(
        max_lessons_per_day=params.max_lessons_per_day,
        max_same_subject_per_day=params.max_same_subject_per_day
    )
    return weights, constraints


def build_schedule_result(schedule, teachers, groups, rooms, subjects, lessons):
    lessons_by_id = {lesson.id: lesson for lesson in lessons}
    subject_names = {subject.id: subject.name for subject in subjects}
    teacher_names = {teacher.id: teacher.name for teacher in teachers}
    groups_by_id = {group.id: group for group in groups}
    room_names = {room.id: room.name for room in rooms}
    ordered_schedule = sorted(
        schedule, key=lambda item: (item.day, item.time_slot, item.lesson_id)
    )
    schedule_result = []
    for item in ordered_schedule:
        lesson = lessons_by_id.get(item.lesson_id)
        if lesson is None or item.room_id not in room_names:
            continue
        lesson_group_ids = get_lesson_group_ids(lesson)
        lesson_groups = [
            groups_by_id[group_id]
            for group_id in lesson_group_ids
            if group_id in groups_by_id
        ]
        if not lesson_groups:
            continue
        primary_group = lesson_groups[0]
        teacher_id = get_item_teacher_id(item, lesson)
        if teacher_id not in teacher_names:
            continue
        schedule_result.append({
            "lesson_id": item.lesson_id,
            "day": item.day + 1,
            "time_slot": item.time_slot + 1,
            "room_id": item.room_id,
            "subject": subject_names[lesson.subject_id],
            "teacher_id": teacher_id,
            "teacher": teacher_names[teacher_id],
            "group_id": primary_group.id,
            "group_ids": lesson_group_ids,
            "group": ", ".join(group.name for group in lesson_groups),
            "groups": [
                {
                    "id": group.id,
                    "name": group.name,
                    "program": group.program,
                    "course": group.course
                }
                for group in lesson_groups
            ],
            "program": primary_group.program,
            "course": primary_group.course,
            "room": room_names[item.room_id],
            "duration": lesson.duration,
            "lesson_type": lesson.lesson_type
        })
    return schedule_result


def filter_schedule_items(
    schedule_items: list[dict],
    group_id: int | None = None,
    teacher_id: int | None = None,
    room_id: int | None = None,
    day: int | None = None,
    q: str | None = None,
    program: str | None = None,
    course: int | None = None
) -> list[dict]:
    query_norm = q.strip().casefold() if q else ""
    program_norm = program.strip() if program else ""
    filtered = []
    for item in schedule_items:
        if group_id is not None:
            ids = item.get("group_ids") or [item.get("group_id")]
            if group_id not in ids:
                continue
        if program_norm:
            item_groups = item.get("groups") or []
            if item_groups:
                if not any(g.get("program") == program_norm for g in item_groups):
                    continue
            elif item.get("program") != program_norm:
                continue
        if course is not None:
            item_groups = item.get("groups") or []
            if item_groups:
                if not any(g.get("course") == course for g in item_groups):
                    continue
            elif item.get("course") != course:
                continue
        if teacher_id is not None and item.get("teacher_id") != teacher_id:
            continue
        if room_id is not None and item.get("room_id") != room_id:
            continue
        if day is not None and item.get("day") != day:
            continue
        if query_norm:
            haystack = " ".join([
                str(item.get("subject", "")),
                str(item.get("teacher", "")),
                str(item.get("group", "")),
                str(item.get("room", "")),
                str(item.get("lesson_type", ""))
            ]).casefold()
            if query_norm not in haystack:
                continue
        filtered.append(item)
    return filtered


def convert_item_inputs(items: list[ScheduleItemInput]) -> list[ScheduleItem]:
    return [
        ScheduleItem(
            lesson_id=item.lesson_id,
            day=item.day - 1,
            time_slot=item.time_slot - 1,
            room_id=item.room_id,
            teacher_id=item.teacher_id
        )
        for item in items
    ]


def run_and_save_schedule(
    algorithm: str,
    teachers,
    groups,
    rooms,
    subjects,
    lessons,
    params: OptimizationParams | None = None,
    name: str | None = None,
    comment: str | None = None,
    dataset_id: int | None = None,
    progress_callback: Callable[[int, str | None], None] | None = None
) -> dict:
    if not lessons:
        raise HTTPException(
            status_code=422,
            detail="В базе данных нет занятий"
        )

    def _emit_progress(percent: int, message: str | None = None):
        if progress_callback is not None:
            progress_callback(percent, message)

    def _on_optimizer_progress(fraction: float, message: str | None = None):
        clamped = max(0.0, min(1.0, float(fraction)))
        percent = int(round(10 + 80 * clamped))
        _emit_progress(percent, message)

    active_params = params or OptimizationParams()
    weights, constraints = extract_weights_and_constraints(active_params)
    days_count = active_params.days_count
    slots_per_day = active_params.slots_per_day

    try:
        optimizer = create_optimizer(
            algorithm,
            teachers,
            groups,
            rooms,
            subjects,
            lessons,
            days_count,
            slots_per_day,
            max_time_in_seconds=active_params.max_time_in_seconds,
            weights=weights,
            constraints=constraints,
            progress_callback=_on_optimizer_progress if progress_callback is not None else None
        )
        result = optimizer.run()
    except (ValueError, RuntimeError) as error:
        raise HTTPException(status_code=422, detail=str(error))

    if result.unassigned:
        raise HTTPException(
            status_code=422,
            detail={
                "message": "Не удалось назначить все занятия",
                "unassigned": result.unassigned
            }
        )

    if result.schedule is None:
        raise HTTPException(
            status_code=422,
            detail="Не удалось построить расписание"
        )

    _emit_progress(93, "Проверка и оценка расписания…")
    errors = validate_schedule(
        result.schedule,
        lessons,
        teachers,
        groups,
        rooms,
        subjects,
        days_count,
        slots_per_day,
        constraints=constraints
    )
    if errors:
        raise HTTPException(
            status_code=422,
            detail={
                "message": "Расписание содержит ошибки",
                "errors": errors
            }
        )

    metrics = evaluate_schedule(
        result.schedule,
        lessons,
        weights=weights,
        rooms=rooms,
        groups=groups
    )
    schedule_result = build_schedule_result(
        result.schedule, teachers, groups, rooms, subjects, lessons
    )

    clean_name = name.strip() if isinstance(name, str) and name.strip() else None
    clean_comment = (
        comment.strip() if isinstance(comment, str) and comment.strip() else None
    )
    resolved_dataset_id = dataset_id
    if resolved_dataset_id is None:
        active_dataset = get_active_dataset()
        if active_dataset is not None:
            resolved_dataset_id = active_dataset["dataset_id"]

    _emit_progress(97, "Сохранение расписания…")
    schedule_id = save_schedule(
        algorithm,
        result.status,
        schedule_result,
        metrics,
        name=clean_name,
        comment=clean_comment,
        dataset_id=resolved_dataset_id
    )
    return {
        "schedule_id": schedule_id,
        "dataset_id": resolved_dataset_id,
        "name": clean_name,
        "comment": clean_comment,
        "algorithm": algorithm,
        "status": result.status,
        "schedule": schedule_result,
        "metrics": metrics
    }
