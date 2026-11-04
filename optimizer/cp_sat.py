from ortools.sat.python import cp_model

from models.schedule import ScheduleItem


class CPSATOptimizer:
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
        self.teachers = teachers
        self.groups = groups
        self.rooms = rooms
        self.subjects = subjects
        self.lessons = lessons

        self.days_count = days_count
        self.slots_per_day = slots_per_day

    def optimize(self):
        model = cp_model.CpModel()

        teachers = {teacher.id: teacher for teacher in self.teachers}
        groups = {group.id: group for group in self.groups}
        subjects = {subject.id: subject for subject in self.subjects}

        variables = {}
        lesson_variables = {}
        group_slots = {}
        teacher_slots = {}
        room_slots = {}
        day_variables = {}

        for lesson in self.lessons:
            lesson_variables[lesson.id] = []

            teacher = teachers[lesson.teacher_id]
            group = groups[lesson.group_id]
            subject = subjects[lesson.subject_id]

            for day in range(self.days_count):
                for time_slot in range(
                    self.slots_per_day - lesson.duration + 1
                ):
                    slots = [
                        (day, slot)
                        for slot in range(
                            time_slot,
                            time_slot + lesson.duration
                        )
                    ]

                    if not all(
                        slot in teacher.available_slots
                        for slot in slots
                    ):
                        continue

                    for room in self.rooms:
                        if room.capacity < group.students_count:
                            continue

                        if not subject.required_equipment.issubset(
                            room.equipment
                        ):
                            continue

                        key = (
                            lesson.id,
                            day,
                            time_slot,
                            room.id
                        )

                        variable = model.NewBoolVar(
                            f"x_{lesson.id}_{day}_{time_slot}_{room.id}"
                        )

                        variables[key] = variable
                        lesson_variables[lesson.id].append(variable)

                        for current_slot in slots:
                            group_key = (group.id, current_slot)
                            teacher_key = (teacher.id, current_slot)
                            room_key = (room.id, current_slot)

                            group_slots.setdefault(
                                group_key, []
                            ).append(variable)

                            teacher_slots.setdefault(
                                teacher_key, []
                            ).append(variable)

                            room_slots.setdefault(
                                room_key, []
                            ).append(variable)

        for lesson in self.lessons:
            options = lesson_variables[lesson.id]

            if not options:
                return None, "INFEASIBLE", None

            model.AddExactlyOne(options)

        for options in group_slots.values():
            model.AddAtMostOne(options)

        for options in teacher_slots.values():
            model.AddAtMostOne(options)

        for options in room_slots.values():
            model.AddAtMostOne(options)

        group_occupancy = {}
        teacher_occupancy = {}

        for group in self.groups:
            for day in range(self.days_count):
                for slot in range(self.slots_per_day):
                    key = (group.id, day, slot)
                    occupied = model.NewBoolVar(
                        f"group_{group.id}_{day}_{slot}"
                    )

                    options = group_slots.get(
                        (group.id, (day, slot)), []
                    )

                    if options:
                        model.Add(sum(options) == occupied)
                    else:
                        model.Add(occupied == 0)

                    group_occupancy[key] = occupied

        for teacher in self.teachers:
            for day in range(self.days_count):
                for slot in range(self.slots_per_day):
                    key = (teacher.id, day, slot)
                    occupied = model.NewBoolVar(
                        f"teacher_{teacher.id}_{day}_{slot}"
                    )

                    options = teacher_slots.get(
                        (teacher.id, (day, slot)), []
                    )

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
                    before = model.NewBoolVar(
                        f"group_before_{group.id}_{day}_{slot}"
                    )
                    after = model.NewBoolVar(
                        f"group_after_{group.id}_{day}_{slot}"
                    )
                    window = model.NewBoolVar(
                        f"group_window_{group.id}_{day}_{slot}"
                    )

                    model.AddMaxEquality(
                        before, occupied[:slot]
                    )
                    model.AddMaxEquality(
                        after, occupied[slot + 1:]
                    )

                    model.Add(window <= before)
                    model.Add(window <= after)
                    model.Add(window + occupied[slot] <= 1)
                    model.Add(
                        window >= before + after - occupied[slot] - 1
                    )

                    group_windows.append(window)

        for teacher in self.teachers:
            for day in range(self.days_count):
                occupied = [
                    teacher_occupancy[(teacher.id, day, slot)]
                    for slot in range(self.slots_per_day)
                ]

                for slot in range(1, self.slots_per_day - 1):
                    before = model.NewBoolVar(
                        f"teacher_before_{teacher.id}_{day}_{slot}"
                    )
                    after = model.NewBoolVar(
                        f"teacher_after_{teacher.id}_{day}_{slot}"
                    )
                    window = model.NewBoolVar(
                        f"teacher_window_{teacher.id}_{day}_{slot}"
                    )

                    model.AddMaxEquality(
                        before, occupied[:slot]
                    )
                    model.AddMaxEquality(
                        after, occupied[slot + 1:]
                    )

                    model.Add(window <= before)
                    model.Add(window <= after)
                    model.Add(window + occupied[slot] <= 1)
                    model.Add(
                        window >= before + after - occupied[slot] - 1
                    )

                    teacher_windows.append(window)

        day_variables = []

        for day in range(self.days_count):
            day_used = model.NewBoolVar(f"day_{day}")

            options = [
                variable
                for key, variable in variables.items()
                if key[1] == day
            ]

            if options:
                model.AddMaxEquality(day_used, options)
            else:
                model.Add(day_used == 0)

            day_variables.append(day_used)

        model.Minimize(
            3 * sum(group_windows)
            + 2 * sum(teacher_windows)
            + sum(day_variables)
        )

        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = 30.0

        status = solver.Solve(model)

        if status not in (
            cp_model.OPTIMAL,
            cp_model.FEASIBLE
        ):
            return None, solver.StatusName(status), None

        schedule = []

        for key, variable in variables.items():
            if solver.Value(variable) == 1:
                lesson_id, day, time_slot, room_id = key

                schedule.append(
                    ScheduleItem(
                        lesson_id=lesson_id,
                        day=day,
                        time_slot=time_slot,
                        room_id=room_id
                    )
                )

        return (
            schedule,
            solver.StatusName(status),
            solver.ObjectiveValue()
        )