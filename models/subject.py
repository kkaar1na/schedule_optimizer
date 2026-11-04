from dataclasses import dataclass


@dataclass
class Subject:
    id: int
    name: str
    required_equipment: set[str]