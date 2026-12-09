from abc import ABC, abstractmethod
from collections.abc import Callable
from dataclasses import dataclass, field

from models.schedule import ScheduleItem
from optimizer.config import ObjectiveWeights, PedagogicalConstraints

ProgressCallback = Callable[[float, str | None], None]


@dataclass
class OptimizationResult:
    schedule: list[ScheduleItem] | None
    status: str
    score: float | None = None
    unassigned: list[int] = field(default_factory=list)
    metrics: dict | None = None

    @property
    def success(self) -> bool:
        return self.schedule is not None and not self.unassigned


class BaseOptimizer(ABC):
    algorithm_name: str = "base"

    @abstractmethod
    def run(self) -> OptimizationResult:
        """Execute optimization and return a unified OptimizationResult."""


def create_optimizer(
    algorithm: str,
    teachers,
    groups,
    rooms,
    subjects,
    lessons,
    days_count: int,
    slots_per_day: int,
    *,
    max_time_in_seconds: float = 60.0,
    weights: ObjectiveWeights | None = None,
    constraints: PedagogicalConstraints | None = None,
    population_size: int = 50,
    generations: int = 100,
    mutation_rate: float = 0.1,
    progress_callback: ProgressCallback | None = None
) -> BaseOptimizer:
    normalized = algorithm.strip().lower().replace("-", "_")
    if normalized == "greedy":
        from optimizer.greedy import GreedyOptimizer

        return GreedyOptimizer(
            teachers,
            groups,
            rooms,
            subjects,
            lessons,
            days_count,
            slots_per_day,
            weights=weights,
            constraints=constraints,
            progress_callback=progress_callback
        )
    if normalized == "genetic":
        from optimizer.genetic import GeneticOptimizer

        return GeneticOptimizer(
            teachers,
            groups,
            rooms,
            subjects,
            lessons,
            days_count,
            slots_per_day,
            population_size=population_size,
            generations=generations,
            mutation_rate=mutation_rate,
            weights=weights,
            constraints=constraints,
            progress_callback=progress_callback
        )
    if normalized == "cp_sat":
        from optimizer.cp_sat import CPSATOptimizer

        return CPSATOptimizer(
            teachers,
            groups,
            rooms,
            subjects,
            lessons,
            days_count,
            slots_per_day,
            max_time_in_seconds=max_time_in_seconds,
            weights=weights,
            constraints=constraints,
            progress_callback=progress_callback
        )
    raise ValueError(f"Неизвестный алгоритм оптимизации: {algorithm}")
