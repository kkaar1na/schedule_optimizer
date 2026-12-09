from matplotlib.figure import Figure

from config import settings


def draw_graph(results, value_key, deviation_key, title, ylabel, filename):
    figure = Figure(figsize=(5 * len(results), 5), layout="constrained")
    axes = figure.subplots(1, len(results), squeeze=False)[0]

    for axis, (dataset, summary) in zip(axes, results.items()):
        for position, stats in enumerate(summary.values()):
            if stats is None:
                axis.text(
                    position, 0.05, "Нет данных",
                    transform=axis.get_xaxis_transform(), ha="center"
                )
                continue

            axis.bar(
                position, stats[value_key], yerr=stats[deviation_key],
                capsize=5, color="#2858a6"
            )

        axis.set_xticks(range(len(summary)), list(summary))
        axis.set_title(dataset)
        axis.set_ylabel(ylabel)
        axis.set_ylim(bottom=0)
        axis.set_axisbelow(True)
        axis.grid(axis="y", alpha=0.3)

    figure.suptitle(title)
    figure.savefig(filename, dpi=300)
    print(f"График сохранён в {filename}")


def save_graphs(results):
    draw_graph(
        results, "mean_score", "score_std",
        "Сравнение качества расписаний", "Целевая функция",
        settings.experiments_dir / "quality_comparison.png"
    )
    draw_graph(
        results, "mean_time", "time_std",
        "Сравнение времени выполнения алгоритмов", "Время, сек.",
        settings.experiments_dir / "time_comparison.png"
    )


if __name__ == "__main__":
    from experiments.experiment_statistics import run_all_experiments

    save_graphs(run_all_experiments())
