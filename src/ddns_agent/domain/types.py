from ipaddress import IPv4Address, IPv6Address
from typing import TypeAlias, TypeVar

IPAddress: TypeAlias = IPv4Address | IPv6Address

IPAddressT = TypeVar(
    "IPAddressT",
    IPv4Address,
    IPv6Address,
)