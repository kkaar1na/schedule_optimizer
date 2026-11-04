from dataclasses import dataclass


@dataclass
class ScheduleItem:
    lesson_id: int
    day: int
    time_slot: int
    room_id: int