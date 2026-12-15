"""Devices connected to the hotspot: radio stations (iw), IP addresses (neighbor table) and names
(reverse DNS against the hotspot's dnsmasq). None of these need root."""

from __future__ import annotations

import asyncio
import json
import random
import socket
import struct

from ..models import HotspotClient
from .run import Runner


def parse_station_dump(text: str) -> dict[str, dict[str, int]]:
    """`iw dev wlan0 station dump` -> {mac: {"signal": dBm, "connected": seconds}}."""
    stations: dict[str, dict[str, int]] = {}
    current: dict[str, int] | None = None
    for line in text.splitlines():
        if line.startswith("Station "):
            current = stations.setdefault(line.split()[1].lower(), {})
        elif current is not None and ":" in line:
            key, _, value = line.strip().partition(":")
            number = value.split()[0] if value.split() else ""
            if key == "signal" and number.lstrip("-").isdigit():
                current["signal"] = int(number)
            elif key == "connected time" and number.isdigit():
                current["connected"] = int(number)
    return stations


def parse_neighbors(text: str) -> dict[str, tuple[str, list[str]]]:
    """`ip -j -4 neigh show dev wlan0` -> {mac: (ip, states)}."""
    neighbors: dict[str, tuple[str, list[str]]] = {}
    for entry in json.loads(text or "[]"):
        if entry.get("lladdr") and entry.get("dst"):
            neighbors[entry["lladdr"].lower()] = (entry["dst"], entry.get("state", []))
    return neighbors


def _ptr_query(ip: str, server: str, timeout: float = 0.5, port: int = 53) -> str | None:
    """A minimal DNS PTR lookup sent to one server (the hotspot's dnsmasq knows DHCP names)."""
    query_id = random.randint(0, 0xFFFF)
    name = ".".join(reversed(ip.split("."))) + ".in-addr.arpa"
    question = b"".join(bytes([len(p)]) + p.encode() for p in name.split(".")) + b"\x00"
    packet = struct.pack(">HHHHHH", query_id, 0x0100, 1, 0, 0, 0) + question + struct.pack(">HH", 12, 1)
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.settimeout(timeout)
        try:
            sock.sendto(packet, (server, port))
            data, _ = sock.recvfrom(512)
        except OSError:
            return None
    if len(data) < 12 or struct.unpack(">H", data[:2])[0] != query_id:
        return None
    answers = struct.unpack(">H", data[6:8])[0]
    if not answers:
        return None

    def read_name(offset: int) -> tuple[str, int]:
        labels, jumped, end = [], False, offset
        while offset < len(data):
            length = data[offset]
            if length == 0:
                offset += 1
                break
            if length & 0xC0 == 0xC0:  # compression pointer
                if not jumped:
                    end = offset + 2
                offset, jumped = ((length & 0x3F) << 8) | data[offset + 1], True
                continue
            labels.append(data[offset + 1 : offset + 1 + length].decode(errors="replace"))
            offset += 1 + length
        return ".".join(labels), (end if jumped else offset)

    _, offset = read_name(12)
    offset += 4  # QTYPE, QCLASS
    _, offset = read_name(offset)
    rtype = struct.unpack(">H", data[offset : offset + 2])[0]
    if rtype != 12:
        return None
    host, _ = read_name(offset + 10)
    return host.split(".")[0] or None


async def hotspot_clients(runner: Runner, device: str, dns_server: str) -> list[HotspotClient]:
    stations_result = await runner("iw", "dev", device, "station", "dump", timeout=5)
    neighbors = parse_neighbors((await runner("ip", "-j", "-4", "neigh", "show", "dev", device)).out)
    if stations_result.ok:
        stations = parse_station_dump(stations_result.out)
    else:  # iw missing: fall back to devices recently seen on the network
        stations = {
            mac: {} for mac, (_, states) in neighbors.items() if set(states) & {"REACHABLE", "DELAY", "PROBE"}
        }
    clients = []
    for mac, info in stations.items():
        ip = neighbors.get(mac, (None, []))[0]
        name = await asyncio.to_thread(_ptr_query, ip, dns_server) if ip else None
        clients.append(
            HotspotClient(
                mac=mac, ip=ip, name=name, signal_dbm=info.get("signal"), connected_s=info.get("connected")
            )
        )
    return sorted(clients, key=lambda c: (c.name or "~", c.mac))
