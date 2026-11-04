from dataclasses import dataclass


@dataclass
class Room:
    id: int
    name: str
    capacity: int
    equipment: set[str]