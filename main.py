import time
from optimizer.cp_sat import CPSATOptimizer

from data.sample_data import (
    teachers,
    groups,
    rooms,
    subjects,
    lessons,
    DAYS_COUNT,
    SLOTS_PER_DAY
)

from optimizer.greedy import GreedyOptimizer
from optimizer.validator import validate_schedule
from optimizer.genetic import GeneticOptimizer
from optimizer.evaluator import evaluate_schedule


optimizer = GreedyOptimizer(
    teachers=teachers,
    groups=groups,
    rooms=rooms,
    subjects=subjects,
    lessons=lessons,
    days_count=DAYS_COUNT,
    slots_per_day=SLOTS_PER_DAY
)

start_time = time.perf_counter()

schedule, unassigned = optimizer.optimize()

greedy_time = time.perf_counter() - start_time


errors = validate_schedule(
    schedule,
    lessons,
    teachers,
    groups,
    rooms,
    subjects,
    DAYS_COUNT,
    SLOTS_PER_DAY
)


print("Результат Greedy:")

for item in schedule:
    print(
        f"Занятие {item.lesson_id}: "
        f"день {item.day + 1}, "
        f"пара {item.time_slot + 1}, "
        f"аудитория {item.room_id}"
    )

print()

print("Не удалось назначить:", unassigned)

print("Количество назначенных занятий:", len(schedule))

if errors:
    print("Ошибки:")
    for error in errors:
        print(error)
else:
    print("Расписание прошло проверку!")

greedy_metrics = evaluate_schedule(schedule, lessons)

print()
print("Оценка расписания Greedy:")
print("Окна у групп:", greedy_metrics["group_windows"])
print("Окна у преподавателей:", greedy_metrics["teacher_windows"])
print("Количество учебных дней:", greedy_metrics["days_count"])
print("Итоговая оценка:", greedy_metrics["score"])



genetic_optimizer = GeneticOptimizer(
    teachers=teachers,
    groups=groups,
    rooms=rooms,
    subjects=subjects,
    lessons=lessons,
    days_count=DAYS_COUNT,
    slots_per_day=SLOTS_PER_DAY,
    population_size=50,
    generations=100,
    mutation_rate=0.1
)

start_time = time.perf_counter()

genetic_schedule, genetic_fitness = genetic_optimizer.optimize()

genetic_time = time.perf_counter() - start_time

print()
print("Результат Genetic Algorithm:")

if genetic_schedule is not None:
    for item in genetic_schedule:
        print(
            f"Занятие {item.lesson_id}: "
            f"день {item.day + 1}, "
            f"пара {item.time_slot + 1}, "
            f"аудитория {item.room_id}"
        )

    print("Целевая функция: ", genetic_fitness)

    genetic_errors = validate_schedule(
        genetic_schedule,
        lessons,
        teachers,
        groups,
        rooms,
        subjects,
        DAYS_COUNT,
        SLOTS_PER_DAY
    )

    if genetic_errors:
        print("Ошибки:")
        for error in genetic_errors:
            print(error)
    else:
        print("Расписание прошло проверку!")
else:
    print("Не удалось сформировать расписание.")

if genetic_schedule is not None:
    genetic_metrics = evaluate_schedule(
        genetic_schedule,
        lessons
    )

    print()
    print("Оценка расписания Genetic Algorithm:")
    print("Окна у групп:", genetic_metrics["group_windows"])
    print("Окна у преподавателей:", genetic_metrics["teacher_windows"])
    print("Количество учебных дней:", genetic_metrics["days_count"])
    print("Итоговая оценка:", genetic_metrics["score"])


cp_sat_optimizer = CPSATOptimizer(
    teachers=teachers,
    groups=groups,
    rooms=rooms,
    subjects=subjects,
    lessons=lessons,
    days_count=DAYS_COUNT,
    slots_per_day=SLOTS_PER_DAY
)

start_time = time.perf_counter()

cp_schedule, cp_status, cp_score = cp_sat_optimizer.optimize()

cp_time = time.perf_counter() - start_time

print()
print("Результат OR-Tools CP-SAT:")
print("Статус:", cp_status)

if cp_schedule is not None:
    for item in cp_schedule:
        print(
            f"Занятие {item.lesson_id}: "
            f"день {item.day + 1}, "
            f"пара {item.time_slot + 1}, "
            f"аудитория {item.room_id}"
        )

    print("Целевая функция:", cp_score)

    cp_errors = validate_schedule(
        cp_schedule,
        lessons,
        teachers,
        groups,
        rooms,
        subjects,
        DAYS_COUNT,
        SLOTS_PER_DAY
    )

    if cp_errors:
        print("Ошибки:")
        for error in cp_errors:
            print(error)
    else:
        print("Расписание прошло проверку!")

    cp_metrics = evaluate_schedule(cp_schedule, lessons)

    print("Окна у групп:", cp_metrics["group_windows"])
    print("Окна у преподавателей:", cp_metrics["teacher_windows"])
    print("Количество учебных дней:", cp_metrics["days_count"])
else:
    print("Не удалось построить расписание.")

print("Время работы:", f"{cp_time:.6f} сек.")


print()
print("=" * 75)
print("ИТОГОВОЕ СРАВНЕНИЕ АЛГОРИТМОВ")
print("=" * 75)

print(
    f"{'Показатель':<30}"
    f"{'Greedy':>14}"
    f"{'Genetic':>14}"
    f"{'CP-SAT':>14}"
)

print("-" * 75)

rows = [
    ("Окна у групп", "group_windows"),
    ("Окна у преподавателей", "teacher_windows"),
    ("Учебные дни", "days_count"),
    ("Целевая функция", "score")
]

for title, key in rows:
    print(
        f"{title:<30}"
        f"{greedy_metrics[key]:>14}"
        f"{genetic_metrics[key]:>14}"
        f"{cp_metrics[key]:>14}"
    )

print("-" * 75)

print(
    f"{'Время (сек.)':<30}"
    f"{greedy_time:>14.6f}"
    f"{genetic_time:>14.6f}"
    f"{cp_time:>14.6f}"
)

print("=" * 75)
