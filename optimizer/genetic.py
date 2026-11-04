
import random

from models.schedule import ScheduleItem
from optimizer.evaluator import evaluate_schedule


class GeneticOptimizer:
    def __init__(
        self,
        teachers,
        groups,
        rooms,
        subjects,
        lessons,
        days_count,
        slots_per_day,
        population_size=50,
        generations=100,
        mutation_rate=0.1
    ):
        self.teachers = teachers
        self.groups = groups
        self.rooms = rooms
        self.subjects = subjects
        self.lessons = lessons

        self.days_count = days_count
        self.slots_per_day = slots_per_day

        self.population_size = population_size
        self.generations = generations
        self.mutation_rate = mutation_rate

        self.teachers_by_id = {t.id: t for t in teachers}
        self.groups_by_id = {g.id: g for g in groups}
        self.rooms_by_id = {r.id: r for r in rooms}
        self.subjects_by_id = {s.id: s for s in subjects}
        self.lessons_by_id = {l.id: l for l in lessons}

        self.candidates_by_lesson = {}
        self.prepare_candidates()

    def prepare_candidates(self):
        for lesson in self.lessons:
            teacher = self.teachers_by_id[lesson.teacher_id]
            group = self.groups_by_id[lesson.group_id]
            subject = self.subjects_by_id[lesson.subject_id]

            candidates = []

            for room in self.rooms:
                if room.capacity < group.students_count:
                    continue

                if not subject.required_equipment.issubset(room.equipment):
                    continue

                for day in range(self.days_count):
                    for time_slot in range(
                        self.slots_per_day - lesson.duration + 1
                    ):
                        available = True

                        for slot in range(
                            time_slot,
                            time_slot + lesson.duration
                        ):
                            if (day, slot) not in teacher.available_slots:
                                available = False
                                break

                        if available:
                            candidates.append(
                                (day, time_slot, room.id)
                            )

            if not candidates:
                raise ValueError(
                    f"Нет допустимых вариантов для занятия {lesson.id}"
                )

            random.shuffle(candidates)
            self.candidates_by_lesson[lesson.id] = candidates

    def is_available(
        self,
        lesson,
        day,
        time_slot,
        room_id,
        group_occupancy,
        teacher_occupancy,
        room_occupancy
    ):
        teacher = self.teachers_by_id[lesson.teacher_id]
        group = self.groups_by_id[lesson.group_id]

        for slot in range(time_slot, time_slot + lesson.duration):
            current_slot = (day, slot)

            if (group.id, current_slot) in group_occupancy:
                return False

            if (teacher.id, current_slot) in teacher_occupancy:
                return False

            if (room_id, current_slot) in room_occupancy:
                return False

        return True

    def add_occupancy(
        self,
        lesson,
        day,
        time_slot,
        room_id,
        group_occupancy,
        teacher_occupancy,
        room_occupancy
    ):
        teacher = self.teachers_by_id[lesson.teacher_id]
        group = self.groups_by_id[lesson.group_id]

        for slot in range(time_slot, time_slot + lesson.duration):
            current_slot = (day, slot)

            group_occupancy.add((group.id, current_slot))
            teacher_occupancy.add((teacher.id, current_slot))
            room_occupancy.add((room_id, current_slot))

    def remove_occupancy(
        self,
        lesson,
        day,
        time_slot,
        room_id,
        group_occupancy,
        teacher_occupancy,
        room_occupancy
    ):
        teacher = self.teachers_by_id[lesson.teacher_id]
        group = self.groups_by_id[lesson.group_id]

        for slot in range(time_slot, time_slot + lesson.duration):
            current_slot = (day, slot)

            group_occupancy.discard((group.id, current_slot))
            teacher_occupancy.discard((teacher.id, current_slot))
            room_occupancy.discard((room_id, current_slot))

    def create_individual(self, preferred=None):
        for attempt in range(10):
            group_occupancy = set()
            teacher_occupancy = set()
            room_occupancy = set()

            individual = []
            lessons = self.lessons.copy()
            random.shuffle(lessons)

            for lesson in lessons:
                candidates = self.candidates_by_lesson[lesson.id]
                start = random.randrange(len(candidates))

                preferred_item = None

                if preferred is not None:
                    preferred_item = preferred.get(lesson.id)

                assigned = False

                if preferred_item is not None:
                    room_id = preferred_item.room_id

                    if self.is_available(
                        lesson,
                        preferred_item.day,
                        preferred_item.time_slot,
                        room_id,
                        group_occupancy,
                        teacher_occupancy,
                        room_occupancy
                    ):
                        day = preferred_item.day
                        time_slot = preferred_item.time_slot

                        individual.append(
                            ScheduleItem(
                                lesson.id,
                                day,
                                time_slot,
                                room_id
                            )
                        )

                        self.add_occupancy(
                            lesson,
                            day,
                            time_slot,
                            room_id,
                            group_occupancy,
                            teacher_occupancy,
                            room_occupancy
                        )

                        assigned = True

                if assigned:
                    continue

                for offset in range(len(candidates)):
                    day, time_slot, room_id = candidates[
                        (start + offset) % len(candidates)
                    ]

                    if self.is_available(
                        lesson,
                        day,
                        time_slot,
                        room_id,
                        group_occupancy,
                        teacher_occupancy,
                        room_occupancy
                    ):
                        individual.append(
                            ScheduleItem(
                                lesson.id,
                                day,
                                time_slot,
                                room_id
                            )
                        )

                        self.add_occupancy(
                            lesson,
                            day,
                            time_slot,
                            room_id,
                            group_occupancy,
                            teacher_occupancy,
                            room_occupancy
                        )

                        assigned = True
                        break

                if not assigned:
                    break

            if len(individual) == len(self.lessons):
                return individual

        return None

    def create_population(self):
        population = []

        for i in range(self.population_size):
            individual = self.create_individual()

            if individual is None:
                raise RuntimeError(
                    "Не удалось создать допустимое расписание"
                )

            population.append(individual)

        return population

    def fitness(self, individual):
        metrics = evaluate_schedule(individual, self.lessons)
        return metrics["score"]

    def selection(self, population):
        population.sort(key=self.fitness)

        return population[:max(2, self.population_size // 2)]

    def crossover(self, parent1, parent2):
        parent1_by_id = {
            item.lesson_id: item for item in parent1
        }
        parent2_by_id = {
            item.lesson_id: item for item in parent2
        }

        preferred = {}

        for lesson in self.lessons:
            if random.random() < 0.5:
                preferred[lesson.id] = parent1_by_id[lesson.id]
            else:
                preferred[lesson.id] = parent2_by_id[lesson.id]

        child = self.create_individual(preferred)

        if child is None:
            child = self.create_individual()

        return child

    def mutation(self, individual):
        individual = individual.copy()

        group_occupancy = set()
        teacher_occupancy = set()
        room_occupancy = set()

        for item in individual:
            lesson = self.lessons_by_id[item.lesson_id]

            self.add_occupancy(
                lesson,
                item.day,
                item.time_slot,
                item.room_id,
                group_occupancy,
                teacher_occupancy,
                room_occupancy
            )

        for i in range(len(individual)):
            if random.random() >= self.mutation_rate:
                continue

            old_item = individual[i]
            lesson = self.lessons_by_id[old_item.lesson_id]

            self.remove_occupancy(
                lesson,
                old_item.day,
                old_item.time_slot,
                old_item.room_id,
                group_occupancy,
                teacher_occupancy,
                room_occupancy
            )

            candidates = self.candidates_by_lesson[lesson.id]
            start = random.randrange(len(candidates))

            for offset in range(len(candidates)):
                day, time_slot, room_id = candidates[
                    (start + offset) % len(candidates)
                ]

                if self.is_available(
                    lesson,
                    day,
                    time_slot,
                    room_id,
                    group_occupancy,
                    teacher_occupancy,
                    room_occupancy
                ):
                    individual[i] = ScheduleItem(
                        lesson.id,
                        day,
                        time_slot,
                        room_id
                    )
                    break

            new_item = individual[i]

            self.add_occupancy(
                lesson,
                new_item.day,
                new_item.time_slot,
                new_item.room_id,
                group_occupancy,
                teacher_occupancy,
                room_occupancy
            )

        return individual

    def optimize(self):
        population = self.create_population()

        best_individual = None
        best_fitness = float("inf")

        for generation in range(self.generations):
            population = self.selection(population)

            current_best = population[0]
            current_fitness = self.fitness(current_best)

            if current_fitness < best_fitness:
                best_fitness = current_fitness
                best_individual = current_best.copy()

            new_population = population.copy()

            while len(new_population) < self.population_size:
                parent1, parent2 = random.sample(population, 2)

                child = self.crossover(parent1, parent2)
                child = self.mutation(child)

                new_population.append(child)

            population = new_population

        return best_individual, best_fitness
