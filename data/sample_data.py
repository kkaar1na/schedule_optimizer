from models.teacher import Teacher
from models.group import Group
from models.room import Room
from models.subject import Subject
from models.lesson import Lesson


DAYS_COUNT = 5
SLOTS_PER_DAY = 6


all_slots = {
    (day, slot)
    for day in range(DAYS_COUNT)
    for slot in range(SLOTS_PER_DAY)
}


teachers = [
    Teacher(1, "Иванов", all_slots.copy()),
    Teacher(2, "Петров", all_slots.copy()),
    Teacher(3, "Сидоров", all_slots.copy()),
    Teacher(4, "Смирнова", all_slots.copy()),
    Teacher(5, "Козлова", all_slots.copy()),
    Teacher(6, "Орлова", all_slots.copy()),
    Teacher(7, "Васильев", all_slots.copy()),
    Teacher(8, "Морозова", all_slots.copy())
]


groups = [
    Group(1, "ИС-21", 25),
    Group(2, "ИС-22", 28),
    Group(3, "ИС-23", 22)
]


rooms = [
    Room(1, "Аудитория 101", 30, {"projector", "computer"}),
    Room(2, "Аудитория 102", 25, {"projector"}),
    Room(3, "Аудитория 103", 35, {"computer"}),
    Room(4, "Аудитория 104", 20, set()),
    Room(5, "Аудитория 105", 40, {"projector", "computer"})
]


subjects = [
    Subject(1, "Математика", set()),
    Subject(2, "Программирование", {"computer"}),
    Subject(3, "Компьютерные сети", {"projector"})
]


lessons = [
    Lesson(1, 1, 1, 1),
    Lesson(2, 2, 1, 2),
    Lesson(3, 3, 1, 3),

    Lesson(4, 1, 2, 1),
    Lesson(5, 2, 2, 2),
    Lesson(6, 3, 2, 3),

    Lesson(7, 1, 3, 1),
    Lesson(8, 2, 3, 2),
    Lesson(9, 3, 3, 3)
]