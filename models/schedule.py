from dataclasses import dataclass


@dataclass
class ScheduleItem:
    lesson_id: int
    day: int
    time_slot: int
    room_id: int
    teacher_id: int | None = None


def get_item_teacher_id(item: ScheduleItem, lesson) -> int:
    if item.teacher_id is not None:
        return item.teacher_id
    return lesson.teacher_id
