
import random

from models.teacher import Teacher
from models.group import Group
from models.room import Room
from models.subject import Subject
from models.lesson import Lesson


def generate_data(
    groups_count,
    teachers_count,
    rooms_count,
    lessons_count,
    seed=42
):
    random.seed(seed)

    days_count = 5
    slots_per_day = 6

    all_slots = {
        (day, slot)
        for day in range(days_count)
        for slot in range(slots_per_day)
    }

    teachers = [
        Teacher(
            i,
            f"Преподаватель {i}",
            all_slots.copy()
        )
        for i in range(1, teachers_count + 1)
    ]

    groups = [
        Group(
            i,
            f"Группа {i}",
            random.randint(20, 30)
        )
        for i in range(1, groups_count + 1)
    ]

    equipment_options = [
        set(),
        {"projector"},
        {"computer"},
        {"projector", "computer"}
    ]

    rooms = [
        Room(
            i,
            f"Аудитория {i}",
            40,
            equipment_options[(i - 1) % len(equipment_options)].copy()
        )
        for i in range(1, rooms_count + 1)
    ]

    subjects = [
        Subject(1, "Математика", set()),
        Subject(2, "Программирование", {"computer"}),
        Subject(3, "Компьютерные сети", {"projector"})
    ]

    lessons = []

    for i in range(1, lessons_count + 1):
        lessons.append(
            Lesson(
                id=i,
                subject_id=random.randint(1, len(subjects)),
                group_id=random.randint(1, groups_count),
                teacher_id=random.randint(1, teachers_count)
            )
        )

    return (
        teachers,
        groups,
        rooms,
        subjects,
        lessons,
        days_count,
        slots_per_day
    )
