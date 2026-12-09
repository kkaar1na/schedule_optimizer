from collections import Counter
from pathlib import Path
import random
import statistics
import time

from data.generator import generate_data
from data.institute_loader import load_institute_data
from optimizer.base import create_optimizer
from optimizer.evaluator import evaluate_schedule
from optimizer.validator import validate_schedule


RUNS = 5
DATASETS = [
    ("Малый", 3, 8, 5, 9),
    ("Средний", 10, 20, 10, 60),
    ("Большой", 30, 50, 20, 180)
]
ALGORITHMS = [
    ("greedy", "Greedy"),
    ("genetic", "Genetic"),
    ("cp_sat", "CP-SAT")
]
INSTITUTE_DIR = Path(__file__).resolve().parent / "data" / "institute"


def run_algorithm(algo_key, data):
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
    try:
        optimizer = create_optimizer(
            algo_key,
            teachers,
            groups,
            rooms,
            subjects,
            lessons,
            days_count,
            slots_per_day
        )
        res = optimizer.run()
    except (ValueError, RuntimeError):
        elapsed = time.perf_counter() - start
        return None, elapsed, False, "ERROR"

    elapsed = time.perf_counter() - start
    if not res.success:
        return None, elapsed, False, res.status

    errors = validate_schedule(
        res.schedule,
        lessons,
        teachers,
        groups,
        rooms,
        subjects,
        days_count,
        slots_per_day
    )
    if errors:
        return None, elapsed, False, "INVALID"

    metrics = evaluate_schedule(
        res.schedule,
        lessons,
        rooms=rooms,
        groups=groups
    )
    return metrics["score"], elapsed, True, res.status


def get_std(values):
    if len(values) < 2:
        return 0.0
    return statistics.stdev(values)


def _run_dataset_benchmark(name, data_provider, runs=RUNS):
    print()
    print("=" * 125)
    print("НАБОР:", name)
    print("=" * 125)

    results = {label: [] for _, label in ALGORITHMS}
    statuses = {label: Counter() for _, label in ALGORITHMS}

    for run in range(runs):
        print(f"\nЗапуск {run + 1}/{runs}")
        data = data_provider(run)

        for algo_key, label in ALGORITHMS:
            if algo_key == "genetic":
                random.seed(1000 + run)

            score, elapsed, success, status = run_algorithm(algo_key, data)
            statuses[label][status] += 1

            if success:
                results[label].append((score, elapsed))

            print(
                f"{label:<10}"
                f"Статус: {status:<10}"
                f"Оценка: {str(score):<8}"
                f"Время: {elapsed if elapsed is not None else 0:.4f} сек."
            )

    print()
    print("-" * 125)
    print(
        f"{'Алгоритм':<12}"
        f"{'Успешно':>12}"
        f"{'Средняя оценка':>17}"
        f"{'Откл. оценки':>15}"
        f"{'Лучшая':>10}"
        f"{'Худшая':>10}"
        f"{'Среднее время':>16}"
        f"{'Откл. времени':>16}"
        f"{'Статусы':>17}"
    )
    print("-" * 125)

    summary = {}
    for _, label in ALGORITHMS:
        values = results[label]
        status_str = ", ".join(f"{k}:{v}" for k, v in statuses[label].items())
        success_rate = len(values) / runs * 100.0
        if not values:
            summary[label] = None
            print(
                f"{label:<12}"
                f"{f'0/{runs} (0%)':>12}"
                f"{'Нет успешных запусков':>42}"
                f"{status_str:>59}"
            )
            continue

        scores = [item[0] for item in values]
        times = [item[1] for item in values]

        mean_score = statistics.mean(scores)
        score_std = get_std(scores)
        mean_time = statistics.mean(times)
        time_std = get_std(times)
        summary[label] = {
            "success_rate": success_rate,
            "statuses": dict(statuses[label]),
            "mean_score": mean_score,
            "score_std": score_std,
            "mean_time": mean_time,
            "time_std": time_std
        }
        print(
            f"{label:<12}"
            f"{f'{len(values)}/{runs} ({success_rate:.0f}%)':>12}"
            f"{mean_score:>17.2f}"
            f"{score_std:>15.2f}"
            f"{min(scores):>10}"
            f"{max(scores):>10}"
            f"{mean_time:>16.4f}"
            f"{time_std:>16.4f}"
            f"{status_str:>17}"
        )

    print("-" * 125)
    return summary


def run_experiment(name, groups_count, teachers_count,
                   rooms_count, lessons_count):
    return _run_dataset_benchmark(
        name,
        lambda run: generate_data(
            groups_count,
            teachers_count,
            rooms_count,
            lessons_count,
            seed=42 + run
        ),
        runs=RUNS
    )


def run_institute_experiment(runs=RUNS):
    teachers, groups, rooms, subjects, lessons = load_institute_data(
        INSTITUTE_DIR, days_count=5, slots_per_day=6
    )
    dataset = (teachers, groups, rooms, subjects, lessons, 5, 6)
    return _run_dataset_benchmark(
        "Реальные данные (data/institute)",
        lambda _run: dataset,
        runs=runs
    )


def run_all_experiments():
    results = {
        name: run_experiment(name, groups, teachers, rooms, lessons)
        for name, groups, teachers, rooms, lessons in DATASETS
    }
    if INSTITUTE_DIR.is_dir():
        results["Институт"] = run_institute_experiment(runs=RUNS)
    return results


if __name__ == "__main__":
    from experiments.experiment_graphs import save_graphs

    save_graphs(run_all_experiments())
