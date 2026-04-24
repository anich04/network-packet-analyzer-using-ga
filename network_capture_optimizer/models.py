from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any


class ProtocolChoice(str, Enum):
    TCP = "TCP"
    UDP = "UDP"
    BOTH = "BOTH"


@dataclass(frozen=True)
class PacketRecord:
    timestamp: float
    length: int
    protocol: str
    src: str
    dst: str
    sport: int | None
    dport: int | None

    @property
    def flow_key(self) -> tuple[str, str, int | None, int | None, str]:
        return (self.src, self.dst, self.sport, self.dport, self.protocol)


@dataclass(frozen=True)
class CaptureStrategy:
    protocol: ProtocolChoice
    port_min: int
    port_max: int
    sampling_rate: float

    def normalized(self) -> "CaptureStrategy":
        low = max(0, min(65535, int(self.port_min)))
        high = max(0, min(65535, int(self.port_max)))
        low, high = sorted((low, high))
        sampling = max(0.1, min(1.0, float(self.sampling_rate)))
        return CaptureStrategy(
            protocol=ProtocolChoice(self.protocol),
            port_min=low,
            port_max=high,
            sampling_rate=round(sampling, 3),
        )

    def to_dict(self) -> dict[str, Any]:
        normalized = self.normalized()
        return {
            "protocol": normalized.protocol.value,
            "port_min": normalized.port_min,
            "port_max": normalized.port_max,
            "sampling_rate": normalized.sampling_rate,
        }


@dataclass(frozen=True)
class FeatureMetrics:
    packet_count: int
    flow_count: int
    protocol_diversity: float
    port_entropy: float
    total_bytes: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "packet_count": self.packet_count,
            "flow_count": self.flow_count,
            "protocol_diversity": round(self.protocol_diversity, 4),
            "port_entropy": round(self.port_entropy, 4),
            "total_bytes": self.total_bytes,
        }


@dataclass(frozen=True)
class StrategyEvaluation:
    strategy: CaptureStrategy
    metrics: FeatureMetrics
    fitness: float
    normalized_scores: dict[str, float]

    def to_dict(self) -> dict[str, Any]:
        return {
            "strategy": self.strategy.to_dict(),
            "metrics": self.metrics.to_dict(),
            "fitness": round(self.fitness, 6),
            "normalized_scores": {
                key: round(value, 6) for key, value in self.normalized_scores.items()
            },
        }


@dataclass(frozen=True)
class GenerationRecord:
    generation: int
    best_fitness: float
    average_fitness: float
    best_strategy: CaptureStrategy
    best_metrics: FeatureMetrics

    def to_dict(self) -> dict[str, Any]:
        return {
            "generation": self.generation,
            "best_fitness": round(self.best_fitness, 6),
            "average_fitness": round(self.average_fitness, 6),
            "best_strategy": self.best_strategy.to_dict(),
            "best_metrics": self.best_metrics.to_dict(),
        }
