from dataclasses import dataclass


@dataclass(frozen=True)
class ObjectiveWeights:
    group_windows: int = 3
    teacher_windows: int = 2
    days_count: int = 1
    single_lesson_day: int = 2
    load_imbalance: int = 1
    room_waste: int = 1


@dataclass(frozen=True)
class PedagogicalConstraints:
    max_lessons_per_day: int | None = None
    max_same_subject_per_day: int | None = None
