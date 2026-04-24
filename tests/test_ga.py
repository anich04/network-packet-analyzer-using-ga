from network_capture_optimizer.genetic import GeneticAlgorithmConfig, run_genetic_algorithm
from network_capture_optimizer.traffic import generate_demo_packets


def test_genetic_algorithm_returns_valid_strategy_and_history() -> None:
    packets = generate_demo_packets(packet_count=220, seed=7)
    config = GeneticAlgorithmConfig(
        generations=5,
        population_size=10,
        elite_count=2,
        mutation_rate=0.18,
        crossover_rate=0.82,
        random_seed=11,
    )
    best_evaluation, history, baseline = run_genetic_algorithm(packets, config)

    assert len(history) == 5
    assert best_evaluation.strategy.port_min <= best_evaluation.strategy.port_max
    assert 0.1 <= best_evaluation.strategy.sampling_rate <= 1.0
    assert best_evaluation.metrics.packet_count > 0
    assert baseline.packet_count == 220
