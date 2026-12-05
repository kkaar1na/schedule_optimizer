
import random
import time
import statistics

from data.generator import generate_data
from optimizer.greedy import GreedyOptimizer
from optimizer.genetic import GeneticOptimizer
from optimizer.cp_sat import CPSATOptimizer
from optimizer.validator import validate_schedule
from optimizer.evaluator import evaluate_schedule


RUNS = 5
DATASETS = [
    ("Малый", 3, 8, 5, 9),
    ("Средний", 10, 20, 10, 60),
    ("Большой", 30, 50, 20, 180)
]


def run_algorithm(name, data):
    (
        teachers,
        groups,
        rooms,
        subjects,
        lessons,
        days_count,
        slots_per_day
    ) = data

    start = time.perf_counter()

    if name == "Greedy":
        optimizer = GreedyOptimizer(
            teachers, groups, rooms, subjects,
            lessons, days_count, slots_per_day
        )
        schedule, unassigned = optimizer.optimize()

        if unassigned:
            return None, None, False

    elif name == "Genetic":
        optimizer = GeneticOptimizer(
            teachers, groups, rooms, subjects,
            lessons, days_count, slots_per_day,
            population_size=50,
            generations=100,
            mutation_rate=0.1
        )
        schedule, score = optimizer.optimize()

    else:
        optimizer = CPSATOptimizer(
            teachers, groups, rooms, subjects,
            lessons, days_count, slots_per_day
        )
        schedule, status, score = optimizer.optimize()

        if schedule is None:
            elapsed = time.perf_counter() - start
            return None, elapsed, False

    elapsed = time.perf_counter() - start

    errors = validate_schedule(
        schedule,
        lessons,
        teachers,
        groups,
        rooms,
        subjects,
        days_count,
        slots_per_day
    )

    if errors:
        return None, elapsed, False

    metrics = evaluate_schedule(schedule, lessons)

    return metrics["score"], elapsed, True


def get_std(values):
    if len(values) < 2:
        return 0.0

    return statistics.stdev(values)


def run_experiment(name, groups_count, teachers_count,
                   rooms_count, lessons_count):

    print()
    print("=" * 110)
    print("НАБОР:", name)
    print("=" * 110)

    data = generate_data(
        groups_count,
        teachers_count,
        rooms_count,
        lessons_count,
        seed=42
    )

    results = {
        "Greedy": [],
        "Genetic": [],
        "CP-SAT": []
    }

    for run in range(RUNS):
        print(f"\nЗапуск {run + 1}/{RUNS}")

        for algorithm in results:
            if algorithm == "Genetic":
                random.seed(1000 + run)

            score, elapsed, success = run_algorithm(
                algorithm, data
            )

            if success:
                results[algorithm].append(
                    (score, elapsed)
                )

            print(
                f"{algorithm:<10}"
                f"Оценка: {str(score):<8}"
                f"Время: {elapsed if elapsed is not None else 0:.4f} сек."
            )

    print()
    print("-" * 110)
    print(
        f"{'Алгоритм':<12}"
        f"{'Успешно':>9}"
        f"{'Средняя оценка':>17}"
        f"{'Откл. оценки':>16}"
        f"{'Лучшая':>10}"
        f"{'Худшая':>10}"
        f"{'Среднее время':>17}"
        f"{'Откл. времени':>17}"
    )
    print("-" * 110)

    summary = {}
    for algorithm, values in results.items():
        if not values:
            summary[algorithm] = None
            print(f"{algorithm:<12}Нет успешных запусков")
            continue

        scores = [item[0] for item in values]
        times = [item[1] for item in values]

        mean_score = statistics.mean(scores)
        score_std = get_std(scores)
        mean_time = statistics.mean(times)
        time_std = get_std(times)
        summary[algorithm] = {
            "mean_score": mean_score,
            "score_std": score_std,
            "mean_time": mean_time,
            "time_std": time_std
        }
        print(
            f"{algorithm:<12}"
            f"{len(values):>5}/{RUNS:<4}"
            f"{mean_score:>17.2f}"
            f"{score_std:>16.2f}"
            f"{min(scores):>10}"
            f"{max(scores):>10}"
            f"{mean_time:>17.4f}"
            f"{time_std:>17.4f}"
        )

    print("-" * 110)
    return summary


def run_all_experiments():
    return {
        name: run_experiment(name, groups, teachers, rooms, lessons)
        for name, groups, teachers, rooms, lessons in DATASETS
    }


if __name__ == "__main__":
    from experiment_graphs import save_graphs

    save_graphs(run_all_experiments())
