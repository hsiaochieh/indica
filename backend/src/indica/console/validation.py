"""Validation shared by all backends."""

from __future__ import annotations

import ipaddress

from .errors import ApiError
from .models import Ipv4Config, Ipv4Method


def validate_ipv4(config: Ipv4Config) -> Ipv4Config:
    """Check a static IPv4 configuration; raise ``ApiError`` with the field that is wrong."""
    if config.method == Ipv4Method.AUTO:
        return Ipv4Config(method=Ipv4Method.AUTO)
    if not config.address:
        raise ApiError("network.invalid_address", field="address")
    prefix = config.prefix or 24
    try:
        address = ipaddress.IPv4Address(config.address)
        iface = ipaddress.IPv4Interface(f"{config.address}/{prefix}")
    except ValueError:
        raise ApiError("network.invalid_address", field="address") from None
    if prefix < 31 and address in (iface.network.network_address, iface.network.broadcast_address):
        raise ApiError("network.invalid_address", field="address")
    gateway = None
    if config.gateway:
        try:
            gateway = ipaddress.IPv4Address(config.gateway)
        except ValueError:
            raise ApiError("network.invalid_address", field="gateway") from None
        if gateway not in iface.network:
            raise ApiError("network.gateway_outside_subnet", field="gateway")
    dns = []
    for i, server in enumerate(config.dns):
        try:
            dns.append(str(ipaddress.IPv4Address(server)))
        except ValueError:
            raise ApiError("network.invalid_address", field=f"dns.{i}") from None
    return Ipv4Config(
        method=Ipv4Method.MANUAL,
        address=str(address),
        prefix=prefix,
        gateway=str(gateway) if gateway else None,
        dns=dns,
    )
