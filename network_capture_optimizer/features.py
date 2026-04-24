from __future__ import annotations

import hashlib
import math
from collections import Counter

from network_capture_optimizer.models import CaptureStrategy, FeatureMetrics, PacketRecord, ProtocolChoice


def _matching_protocol(packet: PacketRecord, strategy: CaptureStrategy) -> bool:
    if strategy.protocol == ProtocolChoice.BOTH:
        return packet.protocol in {"TCP", "UDP"}
    return packet.protocol == strategy.protocol.value


def _matching_port(packet: PacketRecord, strategy: CaptureStrategy) -> bool:
    packet_ports = [port for port in (packet.sport, packet.dport) if port is not None]
    return any(strategy.port_min <= port <= strategy.port_max for port in packet_ports)


def _sampled(packet: PacketRecord, strategy: CaptureStrategy) -> bool:
    key = (
        f"{packet.timestamp:.6f}|{packet.src}|{packet.dst}|{packet.protocol}|"
        f"{packet.sport}|{packet.dport}|{packet.length}|"
        f"{strategy.protocol.value}|{strategy.port_min}|{strategy.port_max}|{strategy.sampling_rate:.3f}"
    )
    digest = hashlib.blake2b(key.encode("utf-8"), digest_size=8).digest()
    ratio = int.from_bytes(digest, "big") / float(2**64 - 1)
    return ratio <= strategy.sampling_rate


def filter_packets_by_strategy(
    packets: list[PacketRecord],
    strategy: CaptureStrategy,
) -> list[PacketRecord]:
    normalized = strategy.normalized()
    captured: list[PacketRecord] = []
    for packet in packets:
        if not _matching_protocol(packet, normalized):
            continue
        if not _matching_port(packet, normalized):
            continue
        if not _sampled(packet, normalized):
            continue
        captured.append(packet)
    return captured


def _port_entropy(packets: list[PacketRecord]) -> float:
    ports = [port for packet in packets for port in (packet.sport, packet.dport) if port is not None]
    if not ports:
        return 0.0
    counts = Counter(ports)
    total = sum(counts.values())
    entropy = 0.0
    for count in counts.values():
        probability = count / total
        entropy -= probability * math.log2(probability)
    return entropy


def compute_feature_metrics(packets: list[PacketRecord]) -> FeatureMetrics:
    flow_count = len({packet.flow_key for packet in packets})
    protocols = {packet.protocol for packet in packets if packet.protocol in {"TCP", "UDP"}}
    protocol_diversity = float(len(protocols))
    return FeatureMetrics(
        packet_count=len(packets),
        flow_count=flow_count,
        protocol_diversity=protocol_diversity,
        port_entropy=_port_entropy(packets),
        total_bytes=sum(packet.length for packet in packets),
    )


def score_metrics(
    metrics: FeatureMetrics,
    baseline: FeatureMetrics,
    weights: dict[str, float],
) -> tuple[float, dict[str, float]]:
    normalized_scores = {
        "packet_count": metrics.packet_count / max(baseline.packet_count, 1),
        "flow_count": metrics.flow_count / max(baseline.flow_count, 1),
        "protocol_diversity": metrics.protocol_diversity / max(baseline.protocol_diversity, 1.0),
        "port_entropy": metrics.port_entropy / max(baseline.port_entropy, 1e-6),
        "total_bytes_cost": metrics.total_bytes / max(baseline.total_bytes, 1),
    }
    fitness = (
        weights["packet_count"] * normalized_scores["packet_count"]
        + weights["flow_count"] * normalized_scores["flow_count"]
        + weights["protocol_diversity"] * normalized_scores["protocol_diversity"]
        + weights["port_entropy"] * normalized_scores["port_entropy"]
        - weights["total_bytes"] * (normalized_scores["total_bytes_cost"] ** 1.08)
    )
    return fitness, normalized_scores
