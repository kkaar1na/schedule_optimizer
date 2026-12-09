from dataclasses import dataclass


@dataclass
class Group:
    id: int
    name: str
    students_count: int
    program: str = ""
    course: int = 1
