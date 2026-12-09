from dataclasses import dataclass


@dataclass
class Lesson:
    id: int
    subject_id: int
    group_id: int
    teacher_id: int
    duration: int = 1
    lesson_type: str = "practice"
    required_equipment: set[str] | None = None
    group_ids: list[int] | None = None
    allowed_teacher_ids: list[int] | None = None

    def __post_init__(self):
        if self.group_ids:
            unique_ids = list(dict.fromkeys(self.group_ids))
            self.group_ids = unique_ids
            self.group_id = unique_ids[0]
        else:
            self.group_ids = [self.group_id]

        if self.allowed_teacher_ids:
            unique_teachers = list(dict.fromkeys(self.allowed_teacher_ids))
            if self.teacher_id not in unique_teachers:
                unique_teachers.insert(0, self.teacher_id)
            self.allowed_teacher_ids = unique_teachers
        else:
            self.allowed_teacher_ids = [self.teacher_id]


def get_lesson_group_ids(lesson) -> list[int]:
    if getattr(lesson, "group_ids", None):
        return list(lesson.group_ids)
    return [lesson.group_id]


def get_lesson_allowed_teacher_ids(lesson) -> list[int]:
    if getattr(lesson, "allowed_teacher_ids", None):
        return list(lesson.allowed_teacher_ids)
    return [lesson.teacher_id]


def get_lesson_students_count(lesson, groups_by_id) -> int:
    return sum(
        groups_by_id[group_id].students_count
        for group_id in get_lesson_group_ids(lesson)
    )


def get_required_equipment(lesson, subject) -> set[str]:
    if lesson.required_equipment is not None:
        return lesson.required_equipment
    return subject.required_equipment

