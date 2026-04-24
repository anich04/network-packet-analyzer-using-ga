from __future__ import annotations

from dataclasses import dataclass, field
from random import Random
from statistics import mean

from network_capture_optimizer.features import compute_feature_metrics, filter_packets_by_strategy, score_metrics
from network_capture_optimizer.models import (
    CaptureStrategy,
    FeatureMetrics,
    GenerationRecord,
    PacketRecord,
    ProtocolChoice,
    StrategyEvaluation,
)


DEFAULT_WEIGHTS = {
    "packet_count": 0.24,
    "flow_count": 0.28,
    "protocol_diversity": 0.18,
    "port_entropy": 0.18,
    "total_bytes": 0.34,
}

CURATED_PORT_ANCHORS = [20, 22, 53, 80, 123, 161, 443, 500, 3306, 5432, 8080, 5000]


@dataclass(frozen=True)
class GeneticAlgorithmConfig:
    generations: int = 18
    population_size: int = 24
    elite_count: int = 3
    mutation_rate: float = 0.22
    crossover_rate: float = 0.86
    tournament_size: int = 3
    random_seed: int = 21
    weights: dict[str, float] = field(default_factory=lambda: dict(DEFAULT_WEIGHTS))

    @classmethod
    def from_payload(cls, payload: dict[str, object]) -> "GeneticAlgorithmConfig":
        weights = dict(DEFAULT_WEIGHTS)
        payload_weights = payload.get("weights", {})
        if isinstance(payload_weights, dict):
            for key, value in payload_weights.items():
                if key in weights:
                    weights[key] = float(value)

        return cls(
            generations=max(2, int(payload.get("generations", 18))),
            population_size=max(6, int(payload.get("population_size", 24))),
            elite_count=max(1, int(payload.get("elite_count", 3))),
            mutation_rate=max(0.01, min(0.9, float(payload.get("mutation_rate", 0.22)))),
            crossover_rate=max(0.05, min(1.0, float(payload.get("crossover_rate", 0.86)))),
            tournament_size=max(2, int(payload.get("tournament_size", 3))),
            random_seed=int(payload.get("random_seed", 21)),
            weights=weights,
        )


def _random_strategy(rng: Random) -> CaptureStrategy:
    protocol = rng.choice(list(ProtocolChoice))
    start = rng.choice(CURATED_PORT_ANCHORS + [rng.randint(1, 62000)])
    span = rng.randint(25, 7000)
    end = min(65535, start + span)
    sampling = round(rng.uniform(0.18, 1.0), 3)
    return CaptureStrategy(protocol=protocol, port_min=start, port_max=end, sampling_rate=sampling).normalized()


def _evaluate_strategy(
    strategy: CaptureStrategy,
    packets: list[PacketRecord],
    baseline: FeatureMetrics,
    weights: dict[str, float],
) -> StrategyEvaluation:
    captured = filter_packets_by_strategy(packets, strategy)
    metrics = compute_feature_metrics(captured)
    fitness, normalized_scores = score_metrics(metrics, baseline, weights)
    return StrategyEvaluation(
        strategy=strategy.normalized(),
        metrics=metrics,
        fitness=fitness,
        normalized_scores=normalized_scores,
    )


def _tournament_select(
    evaluations: list[StrategyEvaluation],
    rng: Random,
    tournament_size: int,
) -> StrategyEvaluation:
    contenders = rng.sample(evaluations, k=min(tournament_size, len(evaluations)))
    return max(contenders, key=lambda item: item.fitness)


def _crossover(
    parent_a: CaptureStrategy,
    parent_b: CaptureStrategy,
    rng: Random,
) -> CaptureStrategy:
    if parent_a.protocol == parent_b.protocol:
        protocol = parent_a.protocol
    else:
        protocol = rng.choice([parent_a.protocol, parent_b.protocol, ProtocolChoice.BOTH])

    port_min = int((parent_a.port_min + parent_b.port_min) / 2)
    port_max = int((parent_a.port_max + parent_b.port_max) / 2)
    if rng.random() < 0.5:
        port_min = min(parent_a.port_min, parent_b.port_min)
    if rng.random() < 0.5:
        port_max = max(parent_a.port_max, parent_b.port_max)

    sampling_rate = round((parent_a.sampling_rate + parent_b.sampling_rate) / 2, 3)
    return CaptureStrategy(
        protocol=protocol,
        port_min=port_min,
        port_max=port_max,
        sampling_rate=sampling_rate,
    ).normalized()


def _mutate(strategy: CaptureStrategy, rng: Random, mutation_rate: float) -> CaptureStrategy:
    protocol = strategy.protocol
    port_min = strategy.port_min
    port_max = strategy.port_max
    sampling_rate = strategy.sampling_rate

    if rng.random() < mutation_rate:
        protocol = rng.choice(list(ProtocolChoice))
    if rng.random() < mutation_rate:
        port_min += rng.randint(-2500, 2500)
    if rng.random() < mutation_rate:
        port_max += rng.randint(-2500, 2500)
    if rng.random() < mutation_rate:
        span = rng.randint(-1000, 1800)
        port_max += span
    if rng.random() < mutation_rate:
        sampling_rate += rng.uniform(-0.18, 0.18)

    return CaptureStrategy(
        protocol=protocol,
        port_min=port_min,
        port_max=port_max,
        sampling_rate=sampling_rate,
    ).normalized()


def run_genetic_algorithm(
    packets: list[PacketRecord],
    config: GeneticAlgorithmConfig,
    progress_callback: callable | None = None,
) -> tuple[StrategyEvaluation, list[GenerationRecord], FeatureMetrics]:
    if not packets:
        raise ValueError("No traffic available to optimize against.")

    rng = Random(config.random_seed)
    baseline = compute_feature_metrics(packets)
    population = [_random_strategy(rng) for _ in range(config.population_size)]

    best_overall: StrategyEvaluation | None = None
    history: list[GenerationRecord] = []

    for generation in range(config.generations):
        evaluations = [
            _evaluate_strategy(strategy, packets, baseline, config.weights)
            for strategy in population
        ]
        evaluations.sort(key=lambda item: item.fitness, reverse=True)
        generation_best = evaluations[0]
        generation_record = GenerationRecord(
            generation=generation,
            best_fitness=generation_best.fitness,
            average_fitness=mean(item.fitness for item in evaluations),
            best_strategy=generation_best.strategy,
            best_metrics=generation_best.metrics,
        )
        history.append(generation_record)

        if best_overall is None or generation_best.fitness > best_overall.fitness:
            best_overall = generation_best

        if progress_callback:
            progress_callback(generation_record, best_overall)

        if generation == config.generations - 1:
            continue

        elite_count = min(config.elite_count, len(evaluations))
        next_population = [item.strategy for item in evaluations[:elite_count]]
        while len(next_population) < config.population_size:
            parent_a = _tournament_select(evaluations, rng, config.tournament_size)
            parent_b = _tournament_select(evaluations, rng, config.tournament_size)
            if rng.random() < config.crossover_rate:
                child = _crossover(parent_a.strategy, parent_b.strategy, rng)
            else:
                child = parent_a.strategy
            next_population.append(_mutate(child, rng, config.mutation_rate))
        population = next_population

    assert best_overall is not None
    return best_overall, history, baseline
