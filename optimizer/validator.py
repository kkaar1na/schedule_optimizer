
from collections import Counter

from models.lesson import (
    get_lesson_allowed_teacher_ids,
    get_lesson_group_ids,
    get_lesson_students_count,
    get_required_equipment
)
from models.schedule import get_item_teacher_id
from optimizer.config import PedagogicalConstraints


def validate_schedule(
    schedule,
    lessons,
    teachers,
    groups,
    rooms,
    subjects,
    days_count,
    slots_per_day,
    constraints: PedagogicalConstraints | None = None
):
    errors = []

    lessons_by_id = {lesson.id: lesson for lesson in lessons}
    teachers_by_id = {teacher.id: teacher for teacher in teachers}
    groups_by_id = {group.id: group for group in groups}
    rooms_by_id = {room.id: room for room in rooms}
    subjects_by_id = {subject.id: subject for subject in subjects}

    assigned_lessons = set()

    group_occupancy = {}
    teacher_occupancy = {}
    room_occupancy = {}
    group_day_load = Counter()
    group_subject_day_load = Counter()

    for item in schedule:
        lesson = lessons_by_id.get(item.lesson_id)

        if lesson is None:
            errors.append(
                f"Неизвестное занятие: {item.lesson_id}"
            )
            continue

        if item.lesson_id in assigned_lessons:
            errors.append(
                f"Занятие {item.lesson_id} назначено несколько раз"
            )
            continue

        assigned_lessons.add(item.lesson_id)

        teacher_id = get_item_teacher_id(item, lesson)
        allowed_teacher_ids = get_lesson_allowed_teacher_ids(lesson)
        teacher = teachers_by_id.get(teacher_id)
        lesson_group_ids = get_lesson_group_ids(lesson)
        lesson_groups = [groups_by_id.get(gid) for gid in lesson_group_ids]
        room = rooms_by_id.get(item.room_id)
        subject = subjects_by_id.get(lesson.subject_id)

        if teacher is None:
            errors.append(
                f"Неизвестный преподаватель у занятия {lesson.id}"
            )
            continue

        if teacher_id not in allowed_teacher_ids:
            errors.append(
                f"Преподаватель {teacher.name} не входит в список допустимых "
                f"для занятия {lesson.id}"
            )

        if any(group is None for group in lesson_groups):
            errors.append(
                f"Неизвестная группа у занятия {lesson.id}"
            )
            continue

        if room is None:
            errors.append(
                f"Неизвестная аудитория у занятия {lesson.id}"
            )
            continue

        if subject is None:
            errors.append(
                f"Неизвестный предмет у занятия {lesson.id}"
            )
            continue

        if lesson.subject_id not in teacher.subject_ids:
            errors.append(
                f"Преподаватель {teacher.name} не преподаёт предмет "
                f"{subject.name} (занятие {lesson.id})"
            )

        if lesson.duration <= 0:
            errors.append(
                f"Некорректная продолжительность занятия {lesson.id}"
            )
            continue

        if not (0 <= item.day < days_count):
            errors.append(
                f"Некорректный день у занятия {lesson.id}"
            )
            continue

        if (
            item.time_slot < 0
            or item.time_slot + lesson.duration > slots_per_day
        ):
            errors.append(
                f"Некорректное время у занятия {lesson.id}"
            )
            continue

        students_count = get_lesson_students_count(lesson, groups_by_id)
        if room.capacity < students_count:
            group_names = ", ".join(group.name for group in lesson_groups)
            errors.append(
                f"Недостаточная вместимость аудитории {room.name} "
                f"для групп {group_names} ({students_count} студ.)"
            )

        required_equipment = get_required_equipment(lesson, subject)
        if not required_equipment.issubset(room.equipment):
            errors.append(
                f"В аудитории {room.name} нет необходимого оборудования "
                f"для предмета {subject.name}"
            )

        for slot in range(
            item.time_slot,
            item.time_slot + lesson.duration
        ):
            current_slot = (item.day, slot)

            if current_slot not in teacher.available_slots:
                errors.append(
                    f"Преподаватель {teacher.name} недоступен "
                    f"для занятия {lesson.id}"
                )

            for group in lesson_groups:
                group_key = (group.id, current_slot)
                if group_key in group_occupancy:
                    errors.append(
                        f"Конфликт занятий у группы {group.name}: "
                        f"{group_occupancy[group_key]} и {lesson.id}"
                    )
                else:
                    group_occupancy[group_key] = lesson.id

            teacher_key = (teacher.id, current_slot)
            room_key = (room.id, current_slot)

            if teacher_key in teacher_occupancy:
                errors.append(
                    f"Конфликт занятий у преподавателя {teacher.name}: "
                    f"{teacher_occupancy[teacher_key]} и {lesson.id}"
                )
            else:
                teacher_occupancy[teacher_key] = lesson.id

            if room_key in room_occupancy:
                errors.append(
                    f"Конфликт в аудитории {room.name}: "
                    f"{room_occupancy[room_key]} и {lesson.id}"
                )
            else:
                room_occupancy[room_key] = lesson.id

        for group in lesson_groups:
            group_day_load[(group.id, item.day)] += lesson.duration
            group_subject_day_load[(group.id, lesson.subject_id, item.day)] += lesson.duration

    if constraints is not None:
        if constraints.max_lessons_per_day is not None:
            for (group_id, day), load in group_day_load.items():
                if load > constraints.max_lessons_per_day:
                    group = groups_by_id[group_id]
                    errors.append(
                        f"Превышен лимит пар в день у группы {group.name} "
                        f"(день {day + 1}: {load} > {constraints.max_lessons_per_day})"
                    )
        if constraints.max_same_subject_per_day is not None:
            for (group_id, subject_id, day), load in group_subject_day_load.items():
                if load > constraints.max_same_subject_per_day:
                    group = groups_by_id[group_id]
                    subject = subjects_by_id[subject_id]
                    errors.append(
                        f"Превышен лимит пар по предмету «{subject.name}» в день "
                        f"у группы {group.name} (день {day + 1}: {load} > "
                        f"{constraints.max_same_subject_per_day})"
                    )

    for lesson in lessons:
        if lesson.id not in assigned_lessons:
            errors.append(
                f"Занятие {lesson.id} не включено в расписание"
            )

    return errors
