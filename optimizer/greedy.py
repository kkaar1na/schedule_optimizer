from collections import Counter

from models.lesson import (
    get_lesson_allowed_teacher_ids,
    get_lesson_group_ids,
    get_lesson_students_count,
    get_required_equipment
)
from models.schedule import ScheduleItem
from optimizer.base import BaseOptimizer, OptimizationResult, ProgressCallback
from optimizer.config import ObjectiveWeights, PedagogicalConstraints
from optimizer.evaluator import evaluate_schedule, room_capacity_waste


class GreedyOptimizer(BaseOptimizer):
    algorithm_name = "greedy"

    def __init__(
        self,
        teachers,
        groups,
        rooms,
        subjects,
        lessons,
        days_count,
        slots_per_day,
        weights: ObjectiveWeights | None = None,
        constraints: PedagogicalConstraints | None = None,
        progress_callback: ProgressCallback | None = None
    ):
        self.teachers = {teacher.id: teacher for teacher in teachers}
        self.groups = {group.id: group for group in groups}
        self.rooms = {room.id: room for room in rooms}
        self.subjects = {subject.id: subject for subject in subjects}

        self.lessons = lessons
        self.days_count = days_count
        self.slots_per_day = slots_per_day
        self.weights = weights or ObjectiveWeights()
        self.constraints = constraints or PedagogicalConstraints()
        self.progress_callback = progress_callback

        self.schedule = []

        self.group_occupancy = set()
        self.teacher_occupancy = set()
        self.room_occupancy = set()
        self.group_day_slots: dict[tuple[int, int], set[int]] = {}
        self.teacher_day_slots: dict[tuple[int, int], set[int]] = {}
        self.group_day_load = Counter()
        self.group_subject_day_load = Counter()

    def _valid_rooms_for_lesson(self, lesson):
        students_count = get_lesson_students_count(lesson, self.groups)
        subject = self.subjects[lesson.subject_id]
        required = get_required_equipment(lesson, subject)
        return sorted(
            [
                room
                for room in self.rooms.values()
                if room.capacity >= students_count and required.issubset(room.equipment)
            ],
            key=lambda r: (r.capacity, r.id)
        )

    def get_lesson_priority(self, lesson):
        """MRV heuristic: fewest feasible (day, slot, room, teacher) options first."""
        valid_rooms = self._valid_rooms_for_lesson(lesson)
        allowed_teachers = [
            self.teachers[tid]
            for tid in get_lesson_allowed_teacher_ids(lesson)
            if tid in self.teachers
        ]
        domain_size = 0
        for teacher in allowed_teachers:
            valid_starts = 0
            for day in range(self.days_count):
                for time_slot in range(self.slots_per_day - lesson.duration + 1):
                    if all(
                        (day, slot) in teacher.available_slots
                        for slot in range(time_slot, time_slot + lesson.duration)
                    ):
                        valid_starts += 1
            domain_size += valid_starts * len(valid_rooms)

        students_count = get_lesson_students_count(lesson, self.groups)
        return (domain_size, -lesson.duration, -students_count, lesson.id)

    def sort_lessons(self):
        return sorted(
            self.lessons,
            key=self.get_lesson_priority
        )

    def is_available(self, lesson, day, time_slot, room, teacher_id=None):
        active_teacher_id = teacher_id if teacher_id is not None else lesson.teacher_id
        teacher = self.teachers[active_teacher_id]
        lesson_group_ids = get_lesson_group_ids(lesson)
        students_count = get_lesson_students_count(lesson, self.groups)
        subject = self.subjects[lesson.subject_id]

        if room.capacity < students_count:
            return False

        if not get_required_equipment(lesson, subject).issubset(room.equipment):
            return False

        for group_id in lesson_group_ids:
            if (
                self.constraints.max_lessons_per_day is not None
                and self.group_day_load[(group_id, day)] + lesson.duration
                > self.constraints.max_lessons_per_day
            ):
                return False
            if (
                self.constraints.max_same_subject_per_day is not None
                and self.group_subject_day_load[
                    (group_id, lesson.subject_id, day)
                ] + lesson.duration
                > self.constraints.max_same_subject_per_day
            ):
                return False

        for slot in range(time_slot, time_slot + lesson.duration):
            current_slot = (day, slot)

            if current_slot not in teacher.available_slots:
                return False

            for group_id in lesson_group_ids:
                if (group_id, current_slot) in self.group_occupancy:
                    return False

            if (active_teacher_id, current_slot) in self.teacher_occupancy:
                return False

            if (room.id, current_slot) in self.room_occupancy:
                return False

        return True

    @staticmethod
    def _delta_windows(existing_slots: set[int], new_slots: range) -> int:
        if not existing_slots:
            return 0
        old_w = (
            max(existing_slots) - min(existing_slots) + 1 - len(existing_slots)
            if len(existing_slots) >= 2
            else 0
        )
        merged = existing_slots.union(new_slots)
        new_w = max(merged) - min(merged) + 1 - len(merged)
        return new_w - old_w

    def _placement_cost(self, lesson, day, time_slot, room, teacher_id) -> tuple:
        new_slots = range(time_slot, time_slot + lesson.duration)
        lesson_group_ids = get_lesson_group_ids(lesson)
        students_count = get_lesson_students_count(lesson, self.groups)

        delta_group_windows = 0
        delta_days = 0
        for group_id in lesson_group_ids:
            existing = self.group_day_slots.get((group_id, day), set())
            if not existing:
                delta_days += 1
            delta_group_windows += self._delta_windows(existing, new_slots)

        teacher_existing = self.teacher_day_slots.get((teacher_id, day), set())
        if not teacher_existing:
            delta_days += 1
        delta_teacher_windows = self._delta_windows(teacher_existing, new_slots)

        waste = room_capacity_waste(room.capacity, students_count)
        score = (
            self.weights.group_windows * delta_group_windows
            + self.weights.teacher_windows * delta_teacher_windows
            + self.weights.days_count * delta_days
            + self.weights.room_waste * waste
        )
        return (score, waste, day, time_slot, room.capacity, room.id, teacher_id)

    def assign_lesson(self, lesson, day, time_slot, room, teacher_id=None):
        active_teacher_id = teacher_id if teacher_id is not None else lesson.teacher_id
        item = ScheduleItem(
            lesson_id=lesson.id,
            day=day,
            time_slot=time_slot,
            room_id=room.id,
            teacher_id=active_teacher_id
        )

        self.schedule.append(item)
        lesson_group_ids = get_lesson_group_ids(lesson)

        for group_id in lesson_group_ids:
            self.group_day_load[(group_id, day)] += lesson.duration
            self.group_subject_day_load[
                (group_id, lesson.subject_id, day)
            ] += lesson.duration
            self.group_day_slots.setdefault((group_id, day), set()).update(
                range(time_slot, time_slot + lesson.duration)
            )

        self.teacher_day_slots.setdefault((active_teacher_id, day), set()).update(
            range(time_slot, time_slot + lesson.duration)
        )

        for slot in range(time_slot, time_slot + lesson.duration):
            current_slot = (day, slot)

            for group_id in lesson_group_ids:
                self.group_occupancy.add((group_id, current_slot))

            self.teacher_occupancy.add((active_teacher_id, current_slot))
            self.room_occupancy.add((room.id, current_slot))

    def _report_progress(self, fraction: float, message: str | None = None):
        if self.progress_callback is not None:
            clamped = max(0.0, min(1.0, float(fraction)))
            self.progress_callback(clamped, message)

    def optimize(self):
        sorted_lessons = self.sort_lessons()
        unassigned = []
        total = max(1, len(sorted_lessons))

        for idx, lesson in enumerate(sorted_lessons, start=1):
            valid_rooms = self._valid_rooms_for_lesson(lesson)
            allowed_teacher_ids = [
                tid for tid in get_lesson_allowed_teacher_ids(lesson)
                if tid in self.teachers
            ]
            best_choice = None
            best_cost = None

            for day in range(self.days_count):
                for time_slot in range(self.slots_per_day - lesson.duration + 1):
                    for teacher_id in allowed_teacher_ids:
                        for room in valid_rooms:
                            if self.is_available(
                                lesson, day, time_slot, room, teacher_id
                            ):
                                cost = self._placement_cost(
                                    lesson, day, time_slot, room, teacher_id
                                )
                                if best_cost is None or cost < best_cost:
                                    best_cost = cost
                                    best_choice = (day, time_slot, room, teacher_id)
                                break  # rooms sorted by capacity asc; first free room is tightest

            if best_choice is not None:
                day, time_slot, room, teacher_id = best_choice
                self.assign_lesson(lesson, day, time_slot, room, teacher_id)
            else:
                unassigned.append(lesson.id)

            self._report_progress(
                idx / total,
                f"Жадный алгоритм: обработано {idx}/{total} занятий…"
            )

        return self.schedule, unassigned

    def run(self) -> OptimizationResult:
        schedule, unassigned = self.optimize()
        if unassigned:
            return OptimizationResult(
                schedule=None,
                status="INFEASIBLE",
                score=None,
                unassigned=unassigned
            )
        metrics = evaluate_schedule(
            schedule,
            self.lessons,
            weights=self.weights,
            rooms=list(self.rooms.values()),
            groups=list(self.groups.values())
        )
        return OptimizationResult(
            schedule=schedule,
            status="SUCCESS",
            score=metrics["score"],
            unassigned=[],
            metrics=metrics
        )
