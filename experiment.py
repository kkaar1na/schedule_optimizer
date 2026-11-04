
import time

from data.generator import generate_data
from optimizer.greedy import GreedyOptimizer
from optimizer.genetic import GeneticOptimizer
from optimizer.cp_sat import CPSATOptimizer
from optimizer.validator import validate_schedule
from optimizer.evaluator import evaluate_schedule


def run_experiment(name, groups_count, teachers_count,
                   rooms_count, lessons_count):

    print()
    print("=" * 75)
    print("НАБОР:", name)
    print("=" * 75)

    (
        teachers,
        groups,
        rooms,
        subjects,
        lessons,
        days_count,
        slots_per_day
    ) = generate_data(
        groups_count,
        teachers_count,
        rooms_count,
        lessons_count
    )

    results = []

    # Greedy
    optimizer = GreedyOptimizer(
        teachers, groups, rooms, subjects,
        lessons, days_count, slots_per_day
    )

    start = time.perf_counter()
    schedule, unassigned = optimizer.optimize()
    elapsed = time.perf_counter() - start

    errors = validate_schedule(
        schedule, lessons, teachers, groups,
        rooms, subjects, days_count, slots_per_day
    )

    if not unassigned and not errors:
        metrics = evaluate_schedule(schedule, lessons)
        results.append(("Greedy", metrics["score"], elapsed, "OK"))
    else:
        results.append(("Greedy", "-", elapsed, "Ошибка"))

    # Genetic Algorithm
    optimizer = GeneticOptimizer(
        teachers, groups, rooms, subjects,
        lessons, days_count, slots_per_day,
        population_size=50,
        generations=100,
        mutation_rate=0.1
    )

    start = time.perf_counter()
    schedule, fitness = optimizer.optimize()
    elapsed = time.perf_counter() - start

    errors = []

    if schedule is not None:
        errors = validate_schedule(
            schedule, lessons, teachers, groups,
            rooms, subjects, days_count, slots_per_day
        )

    if schedule is not None and not errors:
        metrics = evaluate_schedule(schedule, lessons)
        results.append(("Genetic", metrics["score"], elapsed, "OK"))
    else:
        results.append(("Genetic", "-", elapsed, "Ошибка"))

    # CP-SAT
    optimizer = CPSATOptimizer(
        teachers, groups, rooms, subjects,
        lessons, days_count, slots_per_day
    )

    start = time.perf_counter()
    schedule, status, score = optimizer.optimize()
    elapsed = time.perf_counter() - start

    errors = []

    if schedule is not None:
        errors = validate_schedule(
            schedule, lessons, teachers, groups,
            rooms, subjects, days_count, slots_per_day
        )

    if schedule is not None and not errors:
        metrics = evaluate_schedule(schedule, lessons)
        results.append(("CP-SAT", metrics["score"], elapsed, status))
    else:
        results.append(("CP-SAT", "-", elapsed, status))

    print(f"{'Алгоритм':<15}{'Оценка':>15}{'Время':>20}{'Статус':>15}")
    print("-" * 65)

    for algorithm, score, elapsed, status in results:
        print(
            f"{algorithm:<15}"
            f"{str(score):>15}"
            f"{elapsed:>20.6f}"
            f"{status:>15}"
        )


run_experiment("Малый", 3, 8, 5, 9)
run_experiment("Средний", 10, 20, 10, 60)
run_experiment("Большой", 30, 50, 20, 180)
