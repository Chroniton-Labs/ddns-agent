from collections.abc import Callable
from dataclasses import dataclass
from typing import TypeVar, Generic

from pydantic import BaseModel

ProviderT = TypeVar("ProviderT")
ConfigT = TypeVar("ConfigT", bound=BaseModel)


@dataclass(frozen=True, slots=True)
class ProviderPlugin(Generic[ProviderT, ConfigT]):
    api_version: int
    config_model: type[ConfigT]
    create: Callable[[ConfigT], ProviderT]
    display_name: str
    plugin_version: str