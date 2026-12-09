import os
import threading
import time

from ortools.sat.python import cp_model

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


class _ProgressSolutionCallback(cp_model.CpSolverSolutionCallback):
    def __init__(self, on_solution):
        super().__init__()
        self._on_solution = on_solution
        self._lock = threading.Lock()
        self.best_objective: float | None = None
        self.solutions_count: int = 0

    def on_solution_callback(self):
        obj = self.ObjectiveValue()
        with self._lock:
            self.solutions_count += 1
            if self.best_objective is None or obj < self.best_objective:
                self.best_objective = obj
            current_best = self.best_objective
        self._on_solution(current_best)

    def get_best_objective(self) -> float | None:
        with self._lock:
            return self.best_objective


class CPSATOptimizer(BaseOptimizer):
    algorithm_name = "cp_sat"

    def __init__(
        self,
        teachers,
        groups,
        rooms,
        subjects,
        lessons,
        days_count,
        slots_per_day,
        max_time_in_seconds=60.0,
        weights: ObjectiveWeights | None = None,
        constraints: PedagogicalConstraints | None = None,
        progress_callback: ProgressCallback | None = None
    ):
        self.teachers = teachers
        self.groups = groups
        self.rooms = rooms
        self.subjects = subjects
        self.lessons = lessons

        self.days_count = days_count
        self.slots_per_day = slots_per_day
        self.max_time_in_seconds = max_time_in_seconds
        self.weights = weights or ObjectiveWeights()
        self.constraints = constraints or PedagogicalConstraints()
        self.progress_callback = progress_callback

    def _report_progress(self, fraction: float, message: str | None = None):
        if self.progress_callback is not None:
            clamped = max(0.0, min(1.0, float(fraction)))
            self.progress_callback(clamped, message)

    def optimize(self):
        self._report_progress(0.05, "Построение модели CP-SAT…")
        model = cp_model.CpModel()

        teachers_by_id = {teacher.id: teacher for teacher in self.teachers}
        groups_by_id = {group.id: group for group in self.groups}
        subjects_by_id = {subject.id: subject for subject in self.subjects}

        horizon = self.days_count * self.slots_per_day

        time_vars: dict[tuple[int, int, int], cp_model.IntVar] = {}
        room_vars: dict[tuple[int, int], cp_model.IntVar] = {}
        teacher_vars: dict[tuple[int, int], cp_model.IntVar] = {}

        group_slots: dict[tuple[int, tuple[int, int]], list] = {}
        teacher_slots: dict[tuple[int, tuple[int, int]], list] = {}
        group_subject_day_terms: dict[tuple[int, int, int], list] = {}

        group_intervals: dict[int, list] = {}
        teacher_intervals: dict[int, list] = {}
        room_intervals: dict[int, list] = {}
        room_waste_terms = []

        for lesson in self.lessons:
            lesson_group_ids = get_lesson_group_ids(lesson)
            students_count = get_lesson_students_count(lesson, groups_by_id)
            subject = subjects_by_id[lesson.subject_id]
            allowed_teacher_ids = [
                tid for tid in get_lesson_allowed_teacher_ids(lesson)
                if tid in teachers_by_id
            ]
            if not allowed_teacher_ids:
                return None, "INFEASIBLE", None

            # 1. Room selection variables (decomposed from time!)
            required_equipment = get_required_equipment(lesson, subject)
            lesson_room_vars = []
            for room in self.rooms:
                if room.capacity < students_count:
                    continue
                if not required_equipment.issubset(room.equipment):
                    continue
                r_var = model.NewBoolVar(f"r_{lesson.id}_{room.id}")
                room_vars[(lesson.id, room.id)] = r_var
                lesson_room_vars.append((room, r_var))

            if not lesson_room_vars:
                return None, "INFEASIBLE", None

            model.AddExactlyOne([r_var for _, r_var in lesson_room_vars])

            # 2. Teacher selection variables
            lesson_teacher_vars = []
            for tid in allowed_teacher_ids:
                t_sel = model.NewBoolVar(f"p_{lesson.id}_{tid}")
                teacher_vars[(lesson.id, tid)] = t_sel
                lesson_teacher_vars.append((tid, t_sel))

            model.AddExactlyOne([t_sel for _, t_sel in lesson_teacher_vars])

            # 3. Time selection variables (only slots valid for >= 1 allowed teacher)
            lesson_time_vars = []
            start_terms = []
            for day in range(self.days_count):
                for time_slot in range(self.slots_per_day - lesson.duration + 1):
                    slots = [
                        (day, slot)
                        for slot in range(time_slot, time_slot + lesson.duration)
                    ]
                    valid_tids = [
                        tid
                        for tid in allowed_teacher_ids
                        if all(slot in teachers_by_id[tid].available_slots for slot in slots)
                    ]
                    if not valid_tids:
                        continue

                    t_var = model.NewBoolVar(f"t_{lesson.id}_{day}_{time_slot}")
                    time_vars[(lesson.id, day, time_slot)] = t_var
                    lesson_time_vars.append((day, time_slot, slots, valid_tids, t_var))
                    start_terms.append(t_var * (day * self.slots_per_day + time_slot))

                    # Disallow unavailable teacher + time combinations
                    if len(valid_tids) < len(allowed_teacher_ids):
                        valid_set = set(valid_tids)
                        for tid, t_sel in lesson_teacher_vars:
                            if tid not in valid_set:
                                model.Add(t_var + t_sel <= 1)

                    for current_slot in slots:
                        for group_id in lesson_group_ids:
                            group_slots.setdefault(
                                (group_id, current_slot), []
                            ).append(t_var)

                    for group_id in lesson_group_ids:
                        group_subject_day_terms.setdefault(
                            (group_id, lesson.subject_id, day), []
                        ).append(t_var * lesson.duration)

                    # Teacher occupancy links
                    if len(lesson_teacher_vars) == 1:
                        only_tid = lesson_teacher_vars[0][0]
                        for current_slot in slots:
                            teacher_slots.setdefault(
                                (only_tid, current_slot), []
                            ).append(t_var)
                    else:
                        for tid in valid_tids:
                            t_sel = teacher_vars[(lesson.id, tid)]
                            lt_var = model.NewBoolVar(
                                f"lt_{lesson.id}_{tid}_{day}_{time_slot}"
                            )
                            model.Add(lt_var <= t_var)
                            model.Add(lt_var <= t_sel)
                            model.Add(lt_var >= t_var + t_sel - 1)
                            for current_slot in slots:
                                teacher_slots.setdefault(
                                    (tid, current_slot), []
                                ).append(lt_var)

            if not lesson_time_vars:
                return None, "INFEASIBLE", None

            model.AddExactlyOne([t_var for *_, t_var in lesson_time_vars])

            # 4. Decomposed interval constraints for NoOverlap (rooms, teachers, groups)
            start_var = model.NewIntVar(0, max(0, horizon - lesson.duration), f"s_{lesson.id}")
            model.Add(start_var == sum(start_terms))

            for group_id in lesson_group_ids:
                g_interval = model.NewFixedSizeIntervalVar(
                    start_var, lesson.duration, f"gi_{lesson.id}_{group_id}"
                )
                group_intervals.setdefault(group_id, []).append(g_interval)

            for room, r_var in lesson_room_vars:
                r_interval = model.NewOptionalFixedSizeIntervalVar(
                    start_var, lesson.duration, r_var, f"ri_{lesson.id}_{room.id}"
                )
                room_intervals.setdefault(room.id, []).append(r_interval)

                waste = room_capacity_waste(room.capacity, students_count)
                if waste > 0:
                    room_waste_terms.append(r_var * waste)

            for tid, t_sel in lesson_teacher_vars:
                t_interval = model.NewOptionalFixedSizeIntervalVar(
                    start_var, lesson.duration, t_sel, f"ti_{lesson.id}_{tid}"
                )
                teacher_intervals.setdefault(tid, []).append(t_interval)

        for intervals in group_intervals.values():
            if len(intervals) > 1:
                model.AddNoOverlap(intervals)

        for intervals in room_intervals.values():
            if len(intervals) > 1:
                model.AddNoOverlap(intervals)

        for intervals in teacher_intervals.values():
            if len(intervals) > 1:
                model.AddNoOverlap(intervals)

        # Occupancy variables for windows, active days, single-lesson days, load imbalance
        group_occupancy = {}
        teacher_occupancy = {}

        for group in self.groups:
            for day in range(self.days_count):
                for slot in range(self.slots_per_day):
                    key = (group.id, day, slot)
                    occupied = model.NewBoolVar(f"group_{group.id}_{day}_{slot}")
                    options = group_slots.get((group.id, (day, slot)), [])
                    if options:
                        model.Add(sum(options) == occupied)
                    else:
                        model.Add(occupied == 0)
                    group_occupancy[key] = occupied

        for teacher in self.teachers:
            for day in range(self.days_count):
                for slot in range(self.slots_per_day):
                    key = (teacher.id, day, slot)
                    occupied = model.NewBoolVar(f"teacher_{teacher.id}_{day}_{slot}")
                    options = teacher_slots.get((teacher.id, (day, slot)), [])
                    if options:
                        model.Add(sum(options) == occupied)
                    else:
                        model.Add(occupied == 0)
                    teacher_occupancy[key] = occupied

        group_windows = []
        teacher_windows = []

        for group in self.groups:
            for day in range(self.days_count):
                occupied = [
                    group_occupancy[(group.id, day, slot)]
                    for slot in range(self.slots_per_day)
                ]
                for slot in range(1, self.slots_per_day - 1):
                    before = model.NewBoolVar(f"group_before_{group.id}_{day}_{slot}")
                    after = model.NewBoolVar(f"group_after_{group.id}_{day}_{slot}")
                    window = model.NewBoolVar(f"group_window_{group.id}_{day}_{slot}")
                    model.AddMaxEquality(before, occupied[:slot])
                    model.AddMaxEquality(after, occupied[slot + 1:])
                    model.Add(window <= before)
                    model.Add(window <= after)
                    model.Add(window + occupied[slot] <= 1)
                    model.Add(window >= before + after - occupied[slot] - 1)
                    group_windows.append(window)

        for teacher in self.teachers:
            for day in range(self.days_count):
                occupied = [
                    teacher_occupancy[(teacher.id, day, slot)]
                    for slot in range(self.slots_per_day)
                ]
                for slot in range(1, self.slots_per_day - 1):
                    before = model.NewBoolVar(f"teacher_before_{teacher.id}_{day}_{slot}")
                    after = model.NewBoolVar(f"teacher_after_{teacher.id}_{day}_{slot}")
                    window = model.NewBoolVar(f"teacher_window_{teacher.id}_{day}_{slot}")
                    model.AddMaxEquality(before, occupied[:slot])
                    model.AddMaxEquality(after, occupied[slot + 1:])
                    model.Add(window <= before)
                    model.Add(window <= after)
                    model.Add(window + occupied[slot] <= 1)
                    model.Add(window >= before + after - occupied[slot] - 1)
                    teacher_windows.append(window)

        day_variables = []
        single_lesson_day_variables = []
        imbalance_variables = []

        if self.constraints.max_same_subject_per_day is not None:
            for terms in group_subject_day_terms.values():
                model.Add(sum(terms) <= self.constraints.max_same_subject_per_day)

        for group in self.groups:
            group_day_loads = []
            group_adj_loads = []
            group_active_days = []

            for day in range(self.days_count):
                group_day_used = model.NewBoolVar(f"group_day_{group.id}_{day}")
                occupied = [
                    group_occupancy[(group.id, day, slot)]
                    for slot in range(self.slots_per_day)
                ]
                day_load_var = model.NewIntVar(
                    0, self.slots_per_day, f"group_load_{group.id}_{day}"
                )
                model.Add(day_load_var == sum(occupied))

                if self.constraints.max_lessons_per_day is not None:
                    model.Add(day_load_var <= self.constraints.max_lessons_per_day)

                model.AddMaxEquality(group_day_used, occupied)
                day_variables.append(group_day_used)
                group_day_loads.append(day_load_var)
                group_active_days.append(group_day_used)

                if self.weights.single_lesson_day > 0:
                    has_at_least_two = model.NewBoolVar(f"group_ge2_{group.id}_{day}")
                    is_single_day = model.NewBoolVar(f"group_single_{group.id}_{day}")
                    model.Add(day_load_var >= 2).OnlyEnforceIf(has_at_least_two)
                    model.Add(day_load_var <= 1).OnlyEnforceIf(has_at_least_two.Not())
                    model.Add(is_single_day == group_day_used - has_at_least_two)
                    single_lesson_day_variables.append(is_single_day)

                if self.weights.load_imbalance > 0:
                    adj_load = model.NewIntVar(
                        0, self.slots_per_day, f"group_adj_load_{group.id}_{day}"
                    )
                    model.Add(
                        adj_load == day_load_var + self.slots_per_day * (1 - group_day_used)
                    )
                    group_adj_loads.append(adj_load)

            if self.weights.load_imbalance > 0 and self.days_count >= 2:
                has_any_day = model.NewBoolVar(f"group_has_any_{group.id}")
                model.AddMaxEquality(has_any_day, group_active_days)
                max_load = model.NewIntVar(0, self.slots_per_day, f"group_max_load_{group.id}")
                min_active = model.NewIntVar(0, self.slots_per_day, f"group_min_load_{group.id}")
                model.AddMaxEquality(max_load, group_day_loads)
                model.AddMinEquality(min_active, group_adj_loads)

                imbalance = model.NewIntVar(0, self.slots_per_day, f"group_imbalance_{group.id}")
                model.Add(imbalance == max_load - min_active).OnlyEnforceIf(has_any_day)
                model.Add(imbalance == 0).OnlyEnforceIf(has_any_day.Not())
                imbalance_variables.append(imbalance)

        for teacher in self.teachers:
            for day in range(self.days_count):
                teacher_day_used = model.NewBoolVar(f"teacher_day_{teacher.id}_{day}")
                occupied = [
                    teacher_occupancy[(teacher.id, day, slot)]
                    for slot in range(self.slots_per_day)
                ]
                model.AddMaxEquality(teacher_day_used, occupied)
                day_variables.append(teacher_day_used)

        model.Minimize(
            self.weights.group_windows * sum(group_windows)
            + self.weights.teacher_windows * sum(teacher_windows)
            + self.weights.days_count * sum(day_variables)
            + self.weights.single_lesson_day * sum(single_lesson_day_variables)
            + self.weights.load_imbalance * sum(imbalance_variables)
            + self.weights.room_waste * sum(room_waste_terms)
        )

        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = self.max_time_in_seconds
        solver.parameters.num_search_workers = max(1, os.cpu_count() or 1)

        if self.progress_callback is not None:
            self._report_progress(0.15, "Поиск решения CP-SAT…")
            start_time = time.monotonic()
            time_limit = max(1.0, float(self.max_time_in_seconds))
            done_event = threading.Event()

            def _emit_solve_progress(best_obj: float | None):
                elapsed = time.monotonic() - start_time
                ratio = min(0.99, elapsed / time_limit)
                fraction = 0.15 + 0.84 * ratio
                if best_obj is not None:
                    msg = f"Оптимизация CP-SAT (текущая оценка: {int(round(best_obj))})…"
                else:
                    msg = "Поиск решения CP-SAT…"
                self._report_progress(fraction, msg)

            solution_callback = _ProgressSolutionCallback(_emit_solve_progress)

            def _monitor():
                while not done_event.wait(0.4):
                    _emit_solve_progress(solution_callback.get_best_objective())

            monitor_thread = threading.Thread(target=_monitor, daemon=True)
            monitor_thread.start()
            try:
                status = solver.Solve(model, solution_callback)
            finally:
                done_event.set()
                monitor_thread.join(timeout=1.0)
            self._report_progress(1.0, "Оптимизация CP-SAT завершена")
        else:
            status = solver.Solve(model)

        if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            return None, solver.StatusName(status), None

        chosen_time: dict[int, tuple[int, int]] = {}
        for (lesson_id, day, time_slot), var in time_vars.items():
            if solver.Value(var) == 1:
                chosen_time[lesson_id] = (day, time_slot)

        chosen_room: dict[int, int] = {}
        for (lesson_id, room_id), var in room_vars.items():
            if solver.Value(var) == 1:
                chosen_room[lesson_id] = room_id

        chosen_teacher: dict[int, int] = {}
        for (lesson_id, teacher_id), var in teacher_vars.items():
            if solver.Value(var) == 1:
                chosen_teacher[lesson_id] = teacher_id

        schedule = []
        for lesson in self.lessons:
            day, time_slot = chosen_time[lesson.id]
            schedule.append(
                ScheduleItem(
                    lesson_id=lesson.id,
                    day=day,
                    time_slot=time_slot,
                    room_id=chosen_room[lesson.id],
                    teacher_id=chosen_teacher[lesson.id]
                )
            )

        return (
            schedule,
            solver.StatusName(status),
            solver.ObjectiveValue()
        )

    def run(self) -> OptimizationResult:
        schedule, status, score = self.optimize()
        metrics = (
            evaluate_schedule(
                schedule,
                self.lessons,
                weights=self.weights,
                rooms=self.rooms,
                groups=self.groups
            )
            if schedule is not None
            else None
        )
        return OptimizationResult(
            schedule=schedule,
            status=str(status),
            score=score,
            metrics=metrics
        )
