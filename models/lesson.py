from dataclasses import dataclass


@dataclass
class Lesson:
    id: int
    subject_id: int
    group_id: int
    teacher_id: int
    duration: int = 1
