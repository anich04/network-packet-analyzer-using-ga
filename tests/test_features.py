from network_capture_optimizer.features import compute_feature_metrics, filter_packets_by_strategy, score_metrics
from network_capture_optimizer.genetic import DEFAULT_WEIGHTS
from network_capture_optimizer.models import CaptureStrategy, PacketRecord, ProtocolChoice


def test_feature_metrics_and_filtering_are_consistent() -> None:
    packets = [
        PacketRecord(0.1, 120, "TCP", "10.0.0.1", "10.0.0.2", 50000, 443),
        PacketRecord(0.2, 160, "TCP", "10.0.0.3", "10.0.0.4", 50001, 80),
        PacketRecord(0.3, 90, "UDP", "10.0.0.5", "10.0.0.6", 54000, 53),
    ]
    baseline = compute_feature_metrics(packets)

    strategy = CaptureStrategy(
        protocol=ProtocolChoice.TCP,
        port_min=1,
        port_max=1024,
        sampling_rate=1.0,
    )
    captured = filter_packets_by_strategy(packets, strategy)
    captured_metrics = compute_feature_metrics(captured)
    fitness, normalized = score_metrics(captured_metrics, baseline, DEFAULT_WEIGHTS)

    assert len(captured) == 2
    assert captured_metrics.packet_count == 2
    assert captured_metrics.flow_count == 2
    assert captured_metrics.protocol_diversity == 1.0
    assert normalized["packet_count"] == 2 / 3
    assert 0.0 < fitness < 1.0
