from dataclasses import dataclass


@dataclass
class Teacher:
    id: int
    name: str
    available_slots: set[tuple[int, int]]