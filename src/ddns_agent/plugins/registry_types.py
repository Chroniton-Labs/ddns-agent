from dataclasses import dataclass
from enum import Enum
from typing import Generic, TypeVar

from pydantic import BaseModel

from ddns_agent.plugins.base import ProviderPlugin
from ddns_agent.plugins.exceptions import PluginError

ProviderT = TypeVar("ProviderT")


class PluginOrigin(Enum):
    BUILTIN = "builtin"
    ENTRY_POINT = "entry_point"


class Precedence(Enum):
    BUILTIN_WINS = "builtin_wins"
    ENTRY_POINT_WINS = "entry_point_wins"
    ERROR = "error"


@dataclass(frozen=True, slots=True)
class BuiltinPlugin:
    """SQLAlchemy-style lazy pointer to an in-tree ProviderPlugin descriptor."""

    module: str
    attr: str = "PLUGIN"


@dataclass(frozen=True, slots=True)
class Provenance:
    origin: PluginOrigin
    location: str
    distribution: str | None = None
    distribution_version: str | None = None
    shadowed: tuple["Provenance", ...] = ()


@dataclass(frozen=True, slots=True)
class PluginRecord(Generic[ProviderT]):
    """Returned by ProviderRegistry.inspect_all(); exactly one of
    descriptor/error is populated."""

    name: str
    provenance: Provenance
    descriptor: ProviderPlugin[ProviderT, BaseModel] | None
    error: PluginError | None
