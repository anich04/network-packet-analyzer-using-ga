from __future__ import annotations

import os
from pathlib import Path
from random import Random

SCAPY_HOME = Path(__file__).resolve().parent.parent / ".scapy"
SCAPY_HOME.mkdir(exist_ok=True)
os.environ.setdefault("XDG_CONFIG_HOME", str(SCAPY_HOME))
os.environ.setdefault("XDG_CACHE_HOME", str(SCAPY_HOME))

from scapy.all import IP, IPv6, TCP, UDP, rdpcap, sniff  # type: ignore[import-untyped]

from network_capture_optimizer.models import PacketRecord


def generate_demo_packets(packet_count: int = 900, seed: int = 1337) -> list[PacketRecord]:
    rng = Random(seed)
    timestamp = 0.0
    service_profiles = [
        {"protocol": "TCP", "port": 443, "weight": 24, "size": (350, 1500)},
        {"protocol": "TCP", "port": 80, "weight": 18, "size": (300, 1400)},
        {"protocol": "UDP", "port": 53, "weight": 12, "size": (64, 350)},
        {"protocol": "TCP", "port": 22, "weight": 8, "size": (80, 700)},
        {"protocol": "UDP", "port": 123, "weight": 6, "size": (64, 220)},
        {"protocol": "TCP", "port": 3306, "weight": 10, "size": (180, 1100)},
        {"protocol": "TCP", "port": 5432, "weight": 9, "size": (180, 1200)},
        {"protocol": "UDP", "port": 161, "weight": 4, "size": (80, 300)},
        {"protocol": "TCP", "port": 8080, "weight": 5, "size": (240, 1350)},
        {"protocol": "UDP", "port": 5000, "weight": 4, "size": (100, 450)},
    ]
    profile_weights = [profile["weight"] for profile in service_profiles]
    packets: list[PacketRecord] = []

    for _ in range(packet_count):
        timestamp += rng.uniform(0.0005, 0.05)
        profile = rng.choices(service_profiles, weights=profile_weights, k=1)[0]
        src = f"10.{rng.randint(0, 10)}.{rng.randint(0, 40)}.{rng.randint(1, 254)}"
        dst = f"172.16.{rng.randint(0, 30)}.{rng.randint(1, 254)}"
        sport = rng.randint(1024, 65535)
        if rng.random() < 0.2:
            dport = rng.randint(max(1, profile["port"] - 20), min(65535, profile["port"] + 20))
        else:
            dport = profile["port"]
        packets.append(
            PacketRecord(
                timestamp=timestamp,
                length=rng.randint(*profile["size"]),
                protocol=profile["protocol"],
                src=src,
                dst=dst,
                sport=sport,
                dport=dport,
            )
        )

    return packets


def _get_ip_endpoints(packet: object) -> tuple[str, str]:
    if IP in packet:
        return packet[IP].src, packet[IP].dst
    if IPv6 in packet:
        return packet[IPv6].src, packet[IPv6].dst
    return "unknown", "unknown"


def _packet_to_record(packet: object) -> PacketRecord:
    src, dst = _get_ip_endpoints(packet)
    protocol = "OTHER"
    sport: int | None = None
    dport: int | None = None

    if TCP in packet:
        protocol = "TCP"
        sport = int(packet[TCP].sport)
        dport = int(packet[TCP].dport)
    elif UDP in packet:
        protocol = "UDP"
        sport = int(packet[UDP].sport)
        dport = int(packet[UDP].dport)

    packet_time = getattr(packet, "time", 0.0)
    return PacketRecord(
        timestamp=float(packet_time),
        length=int(len(packet)),
        protocol=protocol,
        src=src,
        dst=dst,
        sport=sport,
        dport=dport,
    )


def load_offline_packets(
    pcap_path: str | None = None,
    packet_limit: int = 1200,
) -> tuple[list[PacketRecord], dict[str, str]]:
    if not pcap_path:
        packets = generate_demo_packets(packet_count=packet_limit)
        return packets, {"source_type": "synthetic-demo", "source_label": "Generated demo traffic"}

    source_path = Path(pcap_path).expanduser()
    if not source_path.exists():
        raise FileNotFoundError(f"PCAP file not found: {source_path}")

    raw_packets = rdpcap(str(source_path), count=packet_limit)
    packets = [_packet_to_record(packet) for packet in raw_packets]
    return packets, {"source_type": "pcap", "source_label": str(source_path.resolve())}


def capture_live_packets(
    interface: str | None = None,
    packet_limit: int = 500,
    timeout: int = 8,
) -> tuple[list[PacketRecord], dict[str, str]]:
    sniffed_packets = sniff(iface=interface, count=packet_limit, timeout=timeout, store=True)
    packets = [_packet_to_record(packet) for packet in sniffed_packets]
    label = interface or "default-interface"
    return packets, {"source_type": "live", "source_label": label}
