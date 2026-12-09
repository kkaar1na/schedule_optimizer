from collections import Counter
import random

from models.lesson import (
    get_lesson_allowed_teacher_ids,
    get_lesson_group_ids,
    get_lesson_students_count,
    get_required_equipment
)
from models.schedule import ScheduleItem, get_item_teacher_id
from optimizer.base import BaseOptimizer, OptimizationResult, ProgressCallback
from optimizer.config import ObjectiveWeights, PedagogicalConstraints
from optimizer.evaluator import evaluate_schedule


class GeneticOptimizer(BaseOptimizer):
    algorithm_name = "genetic"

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
        mutation_rate=0.1,
        weights: ObjectiveWeights | None = None,
        constraints: PedagogicalConstraints | None = None,
        tournament_size: int = 3,
        stagnation_limit: int = 25,
        progress_callback: ProgressCallback | None = None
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
        self.weights = weights or ObjectiveWeights()
        self.constraints = constraints or PedagogicalConstraints()
        self.tournament_size = max(2, tournament_size)
        self.stagnation_limit = max(5, stagnation_limit)
        self.progress_callback = progress_callback

        self.teachers_by_id = {t.id: t for t in teachers}
        self.groups_by_id = {g.id: g for g in groups}
        self.rooms_by_id = {r.id: r for r in rooms}
        self.subjects_by_id = {s.id: s for s in subjects}
        self.lessons_by_id = {l.id: l for l in lessons}

        self._fitness_cache: dict[tuple, float] = {}
        self.candidates_by_lesson = {}
        self.prepare_candidates()

    def prepare_candidates(self):
        for lesson in self.lessons:
            students_count = get_lesson_students_count(
                lesson, self.groups_by_id
            )
            subject = self.subjects_by_id[lesson.subject_id]
            allowed_teacher_ids = [
                tid for tid in get_lesson_allowed_teacher_ids(lesson)
                if tid in self.teachers_by_id
            ]
            required_equipment = get_required_equipment(lesson, subject)

            candidates = []

            for room in self.rooms:
                if room.capacity < students_count:
                    continue
                if not required_equipment.issubset(room.equipment):
                    continue

                for teacher_id in allowed_teacher_ids:
                    teacher = self.teachers_by_id[teacher_id]
                    for day in range(self.days_count):
                        for time_slot in range(
                            self.slots_per_day - lesson.duration + 1
                        ):
                            if all(
                                (day, slot) in teacher.available_slots
                                for slot in range(
                                    time_slot, time_slot + lesson.duration
                                )
                            ):
                                candidates.append(
                                    (day, time_slot, room.id, teacher_id)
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
        teacher_id,
        group_occupancy,
        teacher_occupancy,
        room_occupancy,
        group_day_load=None,
        group_subject_day_load=None
    ):
        lesson_group_ids = get_lesson_group_ids(lesson)

        if group_day_load is not None and self.constraints.max_lessons_per_day is not None:
            for group_id in lesson_group_ids:
                if (
                    group_day_load[(group_id, day)] + lesson.duration
                    > self.constraints.max_lessons_per_day
                ):
                    return False

        if (
            group_subject_day_load is not None
            and self.constraints.max_same_subject_per_day is not None
        ):
            for group_id in lesson_group_ids:
                if (
                    group_subject_day_load[(group_id, lesson.subject_id, day)]
                    + lesson.duration
                    > self.constraints.max_same_subject_per_day
                ):
                    return False

        for slot in range(time_slot, time_slot + lesson.duration):
            current_slot = (day, slot)

            for group_id in lesson_group_ids:
                if (group_id, current_slot) in group_occupancy:
                    return False

            if (teacher_id, current_slot) in teacher_occupancy:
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
        teacher_id,
        group_occupancy,
        teacher_occupancy,
        room_occupancy,
        group_day_load=None,
        group_subject_day_load=None
    ):
        lesson_group_ids = get_lesson_group_ids(lesson)

        if group_day_load is not None:
            for group_id in lesson_group_ids:
                group_day_load[(group_id, day)] += lesson.duration
        if group_subject_day_load is not None:
            for group_id in lesson_group_ids:
                group_subject_day_load[(group_id, lesson.subject_id, day)] += lesson.duration

        for slot in range(time_slot, time_slot + lesson.duration):
            current_slot = (day, slot)
            for group_id in lesson_group_ids:
                group_occupancy.add((group_id, current_slot))
            teacher_occupancy.add((teacher_id, current_slot))
            room_occupancy.add((room_id, current_slot))

    def remove_occupancy(
        self,
        lesson,
        day,
        time_slot,
        room_id,
        teacher_id,
        group_occupancy,
        teacher_occupancy,
        room_occupancy,
        group_day_load=None,
        group_subject_day_load=None
    ):
        lesson_group_ids = get_lesson_group_ids(lesson)

        if group_day_load is not None:
            for group_id in lesson_group_ids:
                group_day_load[(group_id, day)] -= lesson.duration
        if group_subject_day_load is not None:
            for group_id in lesson_group_ids:
                group_subject_day_load[(group_id, lesson.subject_id, day)] -= lesson.duration

        for slot in range(time_slot, time_slot + lesson.duration):
            current_slot = (day, slot)
            for group_id in lesson_group_ids:
                group_occupancy.discard((group_id, current_slot))
            teacher_occupancy.discard((teacher_id, current_slot))
            room_occupancy.discard((room_id, current_slot))

    def create_individual(self, preferred=None):
        for _ in range(10):
            group_occupancy = set()
            teacher_occupancy = set()
            room_occupancy = set()
            group_day_load = Counter()
            group_subject_day_load = Counter()

            individual = []
            lessons = self.lessons.copy()
            random.shuffle(lessons)

            for lesson in lessons:
                candidates = self.candidates_by_lesson[lesson.id]
                start = random.randrange(len(candidates))

                preferred_item = preferred.get(lesson.id) if preferred is not None else None
                assigned = False

                if preferred_item is not None:
                    pref_teacher_id = get_item_teacher_id(preferred_item, lesson)
                    if self.is_available(
                        lesson,
                        preferred_item.day,
                        preferred_item.time_slot,
                        preferred_item.room_id,
                        pref_teacher_id,
                        group_occupancy,
                        teacher_occupancy,
                        room_occupancy,
                        group_day_load,
                        group_subject_day_load
                    ):
                        individual.append(
                            ScheduleItem(
                                lesson.id,
                                preferred_item.day,
                                preferred_item.time_slot,
                                preferred_item.room_id,
                                pref_teacher_id
                            )
                        )
                        self.add_occupancy(
                            lesson,
                            preferred_item.day,
                            preferred_item.time_slot,
                            preferred_item.room_id,
                            pref_teacher_id,
                            group_occupancy,
                            teacher_occupancy,
                            room_occupancy,
                            group_day_load,
                            group_subject_day_load
                        )
                        assigned = True

                if assigned:
                    continue

                for offset in range(len(candidates)):
                    day, time_slot, room_id, teacher_id = candidates[
                        (start + offset) % len(candidates)
                    ]

                    if self.is_available(
                        lesson,
                        day,
                        time_slot,
                        room_id,
                        teacher_id,
                        group_occupancy,
                        teacher_occupancy,
                        room_occupancy,
                        group_day_load,
                        group_subject_day_load
                    ):
                        individual.append(
                            ScheduleItem(
                                lesson.id,
                                day,
                                time_slot,
                                room_id,
                                teacher_id
                            )
                        )
                        self.add_occupancy(
                            lesson,
                            day,
                            time_slot,
                            room_id,
                            teacher_id,
                            group_occupancy,
                            teacher_occupancy,
                            room_occupancy,
                            group_day_load,
                            group_subject_day_load
                        )
                        assigned = True
                        break

                if not assigned:
                    break

            if len(individual) == len(self.lessons):
                return individual

        return None

    def _report_progress(self, fraction: float, message: str | None = None):
        if self.progress_callback is not None:
            clamped = max(0.0, min(1.0, float(fraction)))
            self.progress_callback(clamped, message)

    def create_population(self):
        population = []
        total = max(1, self.population_size)

        for idx in range(self.population_size):
            individual = self.create_individual()
            if individual is None:
                raise RuntimeError(
                    "Не удалось создать допустимое расписание"
                )
            population.append(individual)
            self._report_progress(
                0.15 * ((idx + 1) / total),
                "Генетический алгоритм: создание начальной популяции…"
            )

        return population

    def _cache_key(self, individual) -> tuple:
        return tuple(
            sorted(
                (item.lesson_id, item.day, item.time_slot, item.room_id, item.teacher_id)
                for item in individual
            )
        )

    def fitness(self, individual):
        key = self._cache_key(individual)
        cached = self._fitness_cache.get(key)
        if cached is not None:
            return cached
        metrics = evaluate_schedule(
            individual,
            self.lessons,
            weights=self.weights,
            rooms=self.rooms,
            groups=self.groups
        )
        score = metrics["score"]
        self._fitness_cache[key] = score
        return score

    def tournament_select(self, population):
        k = min(self.tournament_size, len(population))
        contenders = random.sample(population, k)
        return min(contenders, key=self.fitness)

    def crossover(self, parent1, parent2):
        parent1_by_id = {item.lesson_id: item for item in parent1}
        parent2_by_id = {item.lesson_id: item for item in parent2}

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

    def _window_lesson_indices(self, individual) -> set[int]:
        """Identify indices of lessons sitting on days with group or teacher windows."""
        group_day_slots: dict[tuple[int, int], set[int]] = {}
        teacher_day_slots: dict[tuple[int, int], set[int]] = {}

        for item in individual:
            lesson = self.lessons_by_id[item.lesson_id]
            teacher_id = get_item_teacher_id(item, lesson)
            slots = range(item.time_slot, item.time_slot + lesson.duration)
            teacher_day_slots.setdefault((teacher_id, item.day), set()).update(slots)
            for gid in get_lesson_group_ids(lesson):
                group_day_slots.setdefault((gid, item.day), set()).update(slots)

        def has_window(slots: set[int]) -> bool:
            return len(slots) >= 2 and (max(slots) - min(slots) + 1 - len(slots)) > 0

        bad_group_days = {k for k, v in group_day_slots.items() if has_window(v)}
        bad_teacher_days = {k for k, v in teacher_day_slots.items() if has_window(v)}

        target_indices = set()
        for idx, item in enumerate(individual):
            lesson = self.lessons_by_id[item.lesson_id]
            teacher_id = get_item_teacher_id(item, lesson)
            if (teacher_id, item.day) in bad_teacher_days:
                target_indices.add(idx)
                continue
            if any((gid, item.day) in bad_group_days for gid in get_lesson_group_ids(lesson)):
                target_indices.add(idx)
        return target_indices

    def mutation(self, individual):
        individual = individual.copy()

        group_occupancy = set()
        teacher_occupancy = set()
        room_occupancy = set()
        group_day_load = Counter()
        group_subject_day_load = Counter()

        for item in individual:
            lesson = self.lessons_by_id[item.lesson_id]
            teacher_id = get_item_teacher_id(item, lesson)
            self.add_occupancy(
                lesson,
                item.day,
                item.time_slot,
                item.room_id,
                teacher_id,
                group_occupancy,
                teacher_occupancy,
                room_occupancy,
                group_day_load,
                group_subject_day_load
            )

        directed_indices = self._window_lesson_indices(individual)

        for i in range(len(individual)):
            effective_rate = (
                min(0.8, self.mutation_rate * 3.0)
                if i in directed_indices
                else self.mutation_rate
            )
            if random.random() >= effective_rate:
                continue

            old_item = individual[i]
            lesson = self.lessons_by_id[old_item.lesson_id]
            old_teacher_id = get_item_teacher_id(old_item, lesson)

            self.remove_occupancy(
                lesson,
                old_item.day,
                old_item.time_slot,
                old_item.room_id,
                old_teacher_id,
                group_occupancy,
                teacher_occupancy,
                room_occupancy,
                group_day_load,
                group_subject_day_load
            )

            candidates = self.candidates_by_lesson[lesson.id]
            start = random.randrange(len(candidates))

            for offset in range(len(candidates)):
                day, time_slot, room_id, teacher_id = candidates[
                    (start + offset) % len(candidates)
                ]

                if self.is_available(
                    lesson,
                    day,
                    time_slot,
                    room_id,
                    teacher_id,
                    group_occupancy,
                    teacher_occupancy,
                    room_occupancy,
                    group_day_load,
                    group_subject_day_load
                ):
                    individual[i] = ScheduleItem(
                        lesson.id,
                        day,
                        time_slot,
                        room_id,
                        teacher_id
                    )
                    break

            new_item = individual[i]
            new_teacher_id = get_item_teacher_id(new_item, lesson)

            self.add_occupancy(
                lesson,
                new_item.day,
                new_item.time_slot,
                new_item.room_id,
                new_teacher_id,
                group_occupancy,
                teacher_occupancy,
                room_occupancy,
                group_day_load,
                group_subject_day_load
            )

        return individual

    def optimize(self):
        population = self.create_population()

        best_individual = None
        best_fitness = float("inf")
        stagnation = 0
        elite_count = max(2, self.population_size // 10)

        total_generations = max(1, self.generations)
        for gen in range(self.generations):
            population.sort(key=self.fitness)
            current_best = population[0]
            current_fitness = self.fitness(current_best)

            if current_fitness < best_fitness:
                best_fitness = current_fitness
                best_individual = current_best.copy()
                stagnation = 0
            else:
                stagnation += 1
                if stagnation >= self.stagnation_limit:
                    break

            self._report_progress(
                0.15 + 0.85 * ((gen + 1) / total_generations),
                f"Генетический алгоритм: поколение {gen + 1}/{total_generations} (оценка: {int(round(best_fitness))})…"
            )

            new_population = [ind.copy() for ind in population[:elite_count]]

            while len(new_population) < self.population_size:
                parent1 = self.tournament_select(population)
                parent2 = self.tournament_select(population)

                child = self.crossover(parent1, parent2)
                if child is None:
                    child = parent1.copy()
                child = self.mutation(child)
                new_population.append(child)

            population = new_population

        self._report_progress(1.0, "Генетический алгоритм завершён")
        return best_individual, best_fitness

    def run(self) -> OptimizationResult:
        schedule, score = self.optimize()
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
            status="SUCCESS" if schedule is not None else "INFEASIBLE",
            score=score,
            metrics=metrics
        )
