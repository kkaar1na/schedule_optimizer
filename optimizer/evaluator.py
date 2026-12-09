from models.lesson import get_lesson_group_ids, get_lesson_students_count
from models.schedule import get_item_teacher_id
from optimizer.config import ObjectiveWeights


ROOM_WASTE_STEP = 20


def room_capacity_waste(room_capacity: int, students_count: int) -> int:
    excess = room_capacity - students_count
    if excess <= 0:
        return 0
    return excess // ROOM_WASTE_STEP


def count_windows(occupied):
    windows = 0

    for slots in occupied.values():
        if len(slots) < 2:
            continue

        first_slot = min(slots)
        last_slot = max(slots)

        windows += last_slot - first_slot + 1 - len(slots)

    return windows


def evaluate_schedule(
    schedule,
    lessons,
    weights: ObjectiveWeights | None = None,
    rooms=None,
    groups=None
):
    active_weights = weights or ObjectiveWeights()
    lessons_by_id = {
        lesson.id: lesson
        for lesson in lessons
    }
    rooms_by_id = {room.id: room for room in rooms} if rooms is not None else None
    groups_by_id = {group.id: group for group in groups} if groups is not None else None

    group_slots = {}
    teacher_slots = {}
    room_waste = 0

    for item in schedule:
        lesson = lessons_by_id[item.lesson_id]
        lesson_group_ids = get_lesson_group_ids(lesson)
        teacher_id = get_item_teacher_id(item, lesson)
        teacher_key = (teacher_id, item.day)

        if teacher_key not in teacher_slots:
            teacher_slots[teacher_key] = set()

        for group_id in lesson_group_ids:
            group_key = (group_id, item.day)
            if group_key not in group_slots:
                group_slots[group_key] = set()
            for slot in range(
                item.time_slot,
                item.time_slot + lesson.duration
            ):
                group_slots[group_key].add(slot)

        for slot in range(
            item.time_slot,
            item.time_slot + lesson.duration
        ):
            teacher_slots[teacher_key].add(slot)

        if rooms_by_id is not None and groups_by_id is not None:
            room = rooms_by_id.get(item.room_id)
            if room is not None:
                students_count = get_lesson_students_count(lesson, groups_by_id)
                room_waste += room_capacity_waste(room.capacity, students_count)

    group_windows = count_windows(group_slots)
    teacher_windows = count_windows(teacher_slots)
    group_days = len(group_slots)
    teacher_days = len(teacher_slots)
    days_count = group_days + teacher_days
    single_lesson_days = sum(
        1 for slots in group_slots.values() if len(slots) == 1
    )

    loads_by_group: dict[int, list[int]] = {}
    for (group_id, _day), slots in group_slots.items():
        loads_by_group.setdefault(group_id, []).append(len(slots))

    load_imbalance = sum(
        max(day_loads) - min(day_loads)
        for day_loads in loads_by_group.values()
        if len(day_loads) >= 2
    )

    score = (
        active_weights.group_windows * group_windows
        + active_weights.teacher_windows * teacher_windows
        + active_weights.days_count * days_count
        + active_weights.single_lesson_day * single_lesson_days
        + active_weights.load_imbalance * load_imbalance
        + active_weights.room_waste * room_waste
    )

    return {
        "group_windows": group_windows,
        "teacher_windows": teacher_windows,
        "group_days": group_days,
        "teacher_days": teacher_days,
        "days_count": days_count,
        "single_lesson_days": single_lesson_days,
        "load_imbalance": load_imbalance,
        "room_waste": room_waste,
        "score": score
    }
