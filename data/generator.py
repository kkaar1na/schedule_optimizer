import random

from models.teacher import Teacher
from models.group import Group
from models.room import Room
from models.subject import Subject
from models.lesson import Lesson


SUBJECT_PROFILES = [
    # Математический блок (обычные аудитории)
    [
        (1, "Математический анализ", set()),
        (2, "Функциональный анализ", set()),
        (3, "Линейная алгебра", set()),
        (4, "Теория вероятностей", set())
    ],
    # Компьютерные науки и программирование (аудитории с оборудованием)
    [
        (5, "Программирование на C++", {"computer"}),
        (6, "Программирование на Python", {"computer"}),
        (7, "Алгоритмы и структуры данных", {"computer"}),
        (8, "Компьютерные сети", {"projector"}),
        (9, "Базы данных", {"computer", "projector"})
    ]
]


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

    subjects = [
        Subject(subject_id, name, required_equipment.copy())
        for profile in SUBJECT_PROFILES
        for subject_id, name, required_equipment in profile
    ]

    teachers = []
    teachers_by_subject = {subject.id: [] for subject in subjects}

    for i in range(1, teachers_count + 1):
        profile = SUBJECT_PROFILES[(i - 1) % len(SUBJECT_PROFILES)]
        profile_index = (i - 1) // len(SUBJECT_PROFILES)
        first_subject_id = profile[profile_index % len(profile)][0]
        second_subject_id = profile[(profile_index + 1) % len(profile)][0]
        teacher_subjects = {first_subject_id, second_subject_id}

        teachers.append(
            Teacher(
                i,
                f"Преподаватель {i}",
                all_slots.copy(),
                teacher_subjects
            )
        )

        for subject_id in teacher_subjects:
            teachers_by_subject[subject_id].append(i)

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

    available_subject_ids = [
        subject_id
        for subject_id, teacher_ids in teachers_by_subject.items()
        if teacher_ids
    ]

    lessons = []

    for i in range(1, lessons_count + 1):
        subject_id = random.choice(available_subject_ids)
        teacher_id = random.choice(teachers_by_subject[subject_id])

        lessons.append(
            Lesson(
                id=i,
                subject_id=subject_id,
                group_id=random.randint(1, groups_count),
                teacher_id=teacher_id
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
