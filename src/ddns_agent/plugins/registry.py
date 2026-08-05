from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from importlib import import_module
from importlib.metadata import EntryPoint, entry_points
from typing import Any, Generic, TypeVar, cast

from pydantic import BaseModel, ValidationError

from ddns_agent.plugins.base import ProviderPlugin
from ddns_agent.plugins.exceptions import (
    DuplicatePluginError,
    IncompatiblePluginError,
    InvalidPluginError,
    PluginConfigurationError,
    PluginCreationError,
    PluginError,
    PluginNotFoundError,
    ProviderError,
)
from ddns_agent.plugins.registry_types import (
    BuiltinPlugin,
    Precedence,
    PluginOrigin,
    PluginRecord,
    Provenance,
)
from ddns_agent.plugins.validation import InvalidProviderError

ProviderT = TypeVar("ProviderT")


@dataclass(frozen=True, slots=True)
class _Registration(Generic[ProviderT]):
    name: str
    provenance: Provenance
    load: Callable[[], object]


class ProviderRegistry(Generic[ProviderT]):
    def __init__(
        self,
        *,
        entry_point_group: str,
        api_version: int,
        kind: str,
        validate_provider: Callable[[object], ProviderT],
        builtins: Mapping[str, BuiltinPlugin] | None = None,
        precedence: Precedence = Precedence.BUILTIN_WINS,
    ) -> None:
        self._entry_point_group = entry_point_group
        self._api_version = api_version
        self._kind = kind
        self._kind_title = kind[:1].upper() + kind[1:]
        self._validate_provider = validate_provider
        self._builtins = dict(builtins or {})
        self._precedence = precedence
        self._registrations: dict[str, _Registration[ProviderT]] | None = None
        self._descriptors: dict[str, ProviderPlugin[ProviderT, BaseModel]] = {}

    # ---- discovery -------------------------------------------------------

    def _enumerate(self) -> dict[str, _Registration[ProviderT]]:
        if self._registrations is not None:
            return self._registrations

        result: dict[str, _Registration[ProviderT]] = {}

        for raw_name, spec in self._builtins.items():
            name = self._normalize_name(raw_name)
            if name in result:
                raise DuplicatePluginError(
                    f"Multiple builtin {self._kind} plugins registered as {name!r}"
                )
            result[name] = self._builtin_registration(name, spec)

        seen: set[str] = set()
        for entry_point in entry_points(group=self._entry_point_group):
            name = self._normalize_name(entry_point.name)
            if name in seen:
                raise DuplicatePluginError(
                    f"Multiple {self._kind} entry points registered as {name!r}"
                )
            seen.add(name)

            registration = self._entry_point_registration(name, entry_point)
            existing = result.get(name)
            if existing is None:
                result[name] = registration
            else:
                result[name] = self._resolve_collision(existing, registration)

        self._registrations = result
        return result

    def _builtin_registration(
        self, name: str, spec: BuiltinPlugin
    ) -> _Registration[ProviderT]:
        provenance = Provenance(
            origin=PluginOrigin.BUILTIN,
            location=f"{spec.module}:{spec.attr}",
        )

        def load(module: str = spec.module, attr: str = spec.attr) -> object:
            return getattr(import_module(module), attr)

        return _Registration(name=name, provenance=provenance, load=load)

    def _entry_point_registration(
        self, name: str, entry_point: EntryPoint
    ) -> _Registration[ProviderT]:
        dist = entry_point.dist
        provenance = Provenance(
            origin=PluginOrigin.ENTRY_POINT,
            location=entry_point.value,
            distribution=dist.name if dist is not None else None,
            distribution_version=dist.version if dist is not None else None,
        )
        return _Registration(
            name=name, provenance=provenance, load=entry_point.load
        )

    def _resolve_collision(
        self,
        builtin: _Registration[ProviderT],
        entry_point: _Registration[ProviderT],
    ) -> _Registration[ProviderT]:
        # `builtin` is always the pre-existing entry (builtins enumerated first).
        if self._precedence is Precedence.ERROR:
            raise DuplicatePluginError(
                f"{self._kind} plugin {builtin.name!r} is provided by both "
                f"{builtin.provenance.location!r} (builtin) and "
                f"{entry_point.provenance.location!r} (entry point)"
            )

        if self._precedence is Precedence.ENTRY_POINT_WINS:
            winner, loser = entry_point, builtin
        else:  # BUILTIN_WINS
            winner, loser = builtin, entry_point

        provenance = replace(
            winner.provenance,
            shadowed=winner.provenance.shadowed + (loser.provenance,),
        )
        return replace(winner, provenance=provenance)

    def refresh(self) -> None:
        self._registrations = None
        self._descriptors = {}

    # ---- lookup ----------------------------------------------------------

    def names(self) -> tuple[str, ...]:
        return tuple(sorted(self._enumerate()))

    def contains(self, name: str) -> bool:
        return self._normalize_name(name) in self._enumerate()

    def provenance(self, name: str) -> Provenance:
        registration = self._enumerate().get(self._normalize_name(name))
        if registration is None:
            raise PluginNotFoundError(self._not_found_message(name))
        return registration.provenance

    # ---- loading ---------------------------------------------------------

    def load_plugin(self, name: str) -> ProviderPlugin[ProviderT, BaseModel]:
        return self._load(name)

    def _load(self, name: str) -> ProviderPlugin[ProviderT, BaseModel]:
        key = self._normalize_name(name)
        registration = self._enumerate().get(key)
        if registration is None:
            raise PluginNotFoundError(self._not_found_message(name))

        if key in self._descriptors:
            return self._descriptors[key]

        try:
            loaded = registration.load()
        except Exception as exc:
            raise InvalidPluginError(
                f"Failed to import {self._kind} plugin {name!r} from "
                f"{registration.provenance.location!r}"
            ) from exc

        descriptor = self._validate_descriptor(key, loaded)
        self._descriptors[key] = descriptor
        return descriptor

    def _validate_descriptor(
        self, name: str, loaded: object
    ) -> ProviderPlugin[ProviderT, BaseModel]:
        if not isinstance(loaded, ProviderPlugin):
            raise InvalidPluginError(
                f"{self._kind_title} plugin {name!r} did not export a "
                "ProviderPlugin descriptor"
            )
        if loaded.api_version != self._api_version:
            raise IncompatiblePluginError(
                f"{self._kind_title} plugin {name!r} uses API version "
                f"{loaded.api_version}; expected {self._api_version}"
            )
        if not isinstance(loaded.config_model, type) or not issubclass(
            loaded.config_model, BaseModel
        ):
            raise InvalidPluginError(
                f"{self._kind} plugin {name!r} has an invalid config model"
            )
        if not callable(loaded.create):
            raise InvalidPluginError(
                f"{self._kind} plugin {name!r} has a non-callable factory"
            )
        return cast(ProviderPlugin[ProviderT, BaseModel], loaded)

    # ---- creation --------------------------------------------------------

    def create(self, name: str, options: Mapping[str, Any]) -> ProviderT:
        plugin = self._load(name)

        try:
            config = plugin.config_model.model_validate(options)
        except ValidationError as exc:
            raise PluginConfigurationError(
                f"Invalid configuration for {self._kind} plugin {name!r}"
            ) from exc

        try:
            candidate = plugin.create(config)
        except ProviderError:
            raise  # a provider that self-diagnoses keeps its specific error
        except Exception as exc:
            raise PluginCreationError(
                f"Failed to create {self._kind} plugin {name!r}"
            ) from exc

        try:
            return self._validate_provider(candidate)
        except InvalidProviderError as exc:
            raise InvalidPluginError(
                f"{self._kind} plugin {name!r} returned an invalid provider: {exc}"
            ) from exc

    # ---- inspection ------------------------------------------------------

    def inspect_all(self) -> list[PluginRecord[ProviderT]]:
        records: list[PluginRecord[ProviderT]] = []
        for name, registration in sorted(self._enumerate().items()):
            try:
                descriptor = self._load(name)
            except PluginError as exc:
                records.append(
                    PluginRecord(
                        name=name,
                        provenance=registration.provenance,
                        descriptor=None,
                        error=exc,
                    )
                )
            else:
                records.append(
                    PluginRecord(
                        name=name,
                        provenance=registration.provenance,
                        descriptor=descriptor,
                        error=None,
                    )
                )
        return records

    # ---- helpers ---------------------------------------------------------

    def _not_found_message(self, name: str) -> str:
        available = ", ".join(self.names()) or "none"
        return (
            f"{self._kind_title} plugin {name!r} is "
            f"not installed. Available plugins: {available}"
        )

    @staticmethod
    def _normalize_name(name: str) -> str:
        return name.strip().lower()
