from models.schedule import ScheduleItem


class GreedyOptimizer:

    def __init__(
        self,
        teachers,
        groups,
        rooms,
        subjects,
        lessons,
        days_count,
        slots_per_day
    ):
        self.teachers = {teacher.id: teacher for teacher in teachers}
        self.groups = {group.id: group for group in groups}
        self.rooms = {room.id: room for room in rooms}
        self.subjects = {subject.id: subject for subject in subjects}

        self.lessons = lessons
        self.days_count = days_count
        self.slots_per_day = slots_per_day

        self.schedule = []

        self.group_occupancy = set()
        self.teacher_occupancy = set()
        self.room_occupancy = set()

    def get_lesson_priority(self, lesson):
        teacher = self.teachers[lesson.teacher_id]

        available_slots = len(teacher.available_slots)

        return available_slots

    def sort_lessons(self):
        return sorted(
            self.lessons,
            key=self.get_lesson_priority
        )

    def is_available(self, lesson, day, time_slot, room):
        teacher = self.teachers[lesson.teacher_id]
        group = self.groups[lesson.group_id]
        subject = self.subjects[lesson.subject_id]

        if room.capacity < group.students_count:
            return False

        if not subject.required_equipment.issubset(room.equipment):
            return False

        for slot in range(
            time_slot,
            time_slot + lesson.duration
        ):
            current_slot = (day, slot)

            if current_slot not in teacher.available_slots:
                return False

            if (lesson.group_id, current_slot) in self.group_occupancy:
                return False

            if (lesson.teacher_id, current_slot) in self.teacher_occupancy:
                return False

            if (room.id, current_slot) in self.room_occupancy:
                return False

        return True

    def assign_lesson(self, lesson, day, time_slot, room):
        item = ScheduleItem(
            lesson_id=lesson.id,
            day=day,
            time_slot=time_slot,
            room_id=room.id
        )

        self.schedule.append(item)

        for slot in range(
            time_slot,
            time_slot + lesson.duration
        ):
            current_slot = (day, slot)

            self.group_occupancy.add(
                (lesson.group_id, current_slot)
            )

            self.teacher_occupancy.add(
                (lesson.teacher_id, current_slot)
            )

            self.room_occupancy.add(
                (room.id, current_slot)
            )

    def optimize(self):
        sorted_lessons = self.sort_lessons()

        unassigned = []

        for lesson in sorted_lessons:
            assigned = False

            for day in range(self.days_count):
                if assigned:
                    break

                for time_slot in range(
                    self.slots_per_day - lesson.duration + 1
                ):
                    if assigned:
                        break

                    for room in self.rooms.values():
                        if self.is_available(
                            lesson,
                            day,
                            time_slot,
                            room
                        ):
                            self.assign_lesson(
                                lesson,
                                day,
                                time_slot,
                                room
                            )

                            assigned = True
                            break

            if not assigned:
                unassigned.append(lesson.id)

        return self.schedule, unassigned