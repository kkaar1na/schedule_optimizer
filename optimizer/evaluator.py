
def count_windows(occupied):
    windows = 0

    for slots in occupied.values():
        if len(slots) < 2:
            continue

        first_slot = min(slots)
        last_slot = max(slots)

        windows += last_slot - first_slot + 1 - len(slots)

    return windows


def evaluate_schedule(schedule, lessons):
    lessons_by_id = {
        lesson.id: lesson
        for lesson in lessons
    }

    group_slots = {}
    teacher_slots = {}
    used_days = set()

    for item in schedule:
        lesson = lessons_by_id[item.lesson_id]

        group_key = (lesson.group_id, item.day)
        teacher_key = (lesson.teacher_id, item.day)

        if group_key not in group_slots:
            group_slots[group_key] = set()

        if teacher_key not in teacher_slots:
            teacher_slots[teacher_key] = set()

        for slot in range(
            item.time_slot,
            item.time_slot + lesson.duration
        ):
            group_slots[group_key].add(slot)
            teacher_slots[teacher_key].add(slot)

        used_days.add(item.day)

    group_windows = count_windows(group_slots)
    teacher_windows = count_windows(teacher_slots)
    days_count = len(used_days)

    score = (
        3 * group_windows
        + 2 * teacher_windows
        + days_count
    )

    return {
        "group_windows": group_windows,
        "teacher_windows": teacher_windows,
        "days_count": days_count,
        "score": score
    }
