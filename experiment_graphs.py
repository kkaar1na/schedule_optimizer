
import matplotlib.pyplot as plt
import numpy as np


algorithms = ["Greedy", "Genetic", "CP-SAT"]
datasets = ["Малый", "Средний", "Большой"]

scores = {
    "Малый": [1.00, 2.20, 1.00],
    "Средний": [68.00, 14.60, 2.00],
    "Большой": [202.00, 160.40, 2.00]
}

score_std = {
    "Малый": [0.00, 0.45, 0.00],
    "Средний": [0.00, 4.04, 0.00],
    "Большой": [0.00, 16.13, 0.00]
}

times = {
    "Малый": [0.0001, 0.1276, 0.1923],
    "Средний": [0.0010, 0.8453, 2.5354],
    "Большой": [0.0095, 2.8728, 23.0464]
}

time_std = {
    "Малый": [0.0000, 0.0054, 0.0079],
    "Средний": [0.0000, 0.0402, 0.3107],
    "Большой": [0.0005, 0.2241, 5.1400]
}


def draw_graph(data, deviations, title, ylabel, filename):
    fig, axes = plt.subplots(1, 3, figsize=(15, 5))

    for i, dataset in enumerate(datasets):
        values = data[dataset]
        errors = deviations[dataset]

        axes[i].bar(
            algorithms,
            values,
            yerr=errors,
            capsize=5
        )

        axes[i].set_title(dataset)
        axes[i].set_ylabel(ylabel)
        axes[i].grid(axis="y", alpha=0.3)

    fig.suptitle(title)
    fig.tight_layout()

    plt.savefig(filename, dpi=300)
    plt.show()


draw_graph(
    scores,
    score_std,
    "Сравнение качества расписаний",
    "Целевая функция",
    "quality_comparison.png"
)

draw_graph(
    times,
    time_std,
    "Сравнение времени выполнения алгоритмов",
    "Время, сек.",
    "time_comparison.png"
)
