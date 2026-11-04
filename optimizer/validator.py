
def validate_schedule(
    schedule,
    lessons,
    teachers,
    groups,
    rooms,
    subjects,
    days_count,
    slots_per_day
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

        teacher = teachers_by_id.get(lesson.teacher_id)
        group = groups_by_id.get(lesson.group_id)
        room = rooms_by_id.get(item.room_id)
        subject = subjects_by_id.get(lesson.subject_id)

        if teacher is None:
            errors.append(
                f"Неизвестный преподаватель у занятия {lesson.id}"
            )
            continue

        if group is None:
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

        if room.capacity < group.students_count:
            errors.append(
                f"Недостаточная вместимость аудитории {room.name} "
                f"для группы {group.name}"
            )

        if not subject.required_equipment.issubset(room.equipment):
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

            group_key = (group.id, current_slot)
            teacher_key = (teacher.id, current_slot)
            room_key = (room.id, current_slot)

            if group_key in group_occupancy:
                errors.append(
                    f"Конфликт занятий у группы {group.name}: "
                    f"{group_occupancy[group_key]} и {lesson.id}"
                )
            else:
                group_occupancy[group_key] = lesson.id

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

    for lesson in lessons:
        if lesson.id not in assigned_lessons:
            errors.append(
                f"Занятие {lesson.id} не включено в расписание"
            )

    return errors
