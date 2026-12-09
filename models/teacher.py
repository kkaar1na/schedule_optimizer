from dataclasses import dataclass, field


@dataclass
class Teacher:
    id: int
    name: str
    available_slots: set[tuple[int, int]]
    subject_ids: set[int] = field(default_factory=set)
