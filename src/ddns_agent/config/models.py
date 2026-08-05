import re
from datetime import timedelta
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from ddns_agent.domain.types import DiscoveryPolicy, RecordType


class _Base(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ProviderInstance(_Base):
    """A named instance of a plugin.

    ``type`` is the registry plugin name; ``options`` is passed straight to
    that plugin's own config_model (after secret references are resolved), so
    the config layer never needs to know a plugin's option schema.
    """

    type: str
    options: dict[str, Any] = Field(default_factory=dict)


class FamilyDiscovery(_Base):
    providers: tuple[str, ...]  # ranked ip_provider instance ids
    policy: DiscoveryPolicy = DiscoveryPolicy.PRIORITY
    minimum_responses: int | None = None  # majority quorum; None -> auto

    @model_validator(mode="after")
    def _check_quorum(self) -> "FamilyDiscovery":
        if self.minimum_responses is None:
            return self
        if self.minimum_responses < 1:
            raise ValueError("minimum_responses must be >= 1")
        if (
            self.policy is DiscoveryPolicy.MAJORITY
            and self.minimum_responses > len(self.providers)
        ):
            raise ValueError(
                f"majority requires minimum_responses "
                f"({self.minimum_responses}) <= number of providers "
                f"({len(self.providers)})"
            )
        return self


class IpDiscovery(_Base):
    ipv4: FamilyDiscovery | None = None
    ipv6: FamilyDiscovery | None = None


class RecordConfig(_Base):
    name: str
    type: RecordType
    zone: str
    dns_provider: str  # id referencing dns_providers
    ttl: int = 300


_DURATION_UNITS = {"s": 1, "m": 60, "h": 3600, "d": 86400}
_DURATION_TERM = re.compile(r"(\d+(?:\.\d+)?)([smhd])")


def parse_duration(value: object) -> timedelta:
    """Parse a duration: a timedelta (passthrough), seconds (int/float), or a
    unit string like '30s', '5m', '1h6m'."""
    if isinstance(value, bool):
        raise ValueError(f"invalid duration {value!r}: bool is not a duration")
    if isinstance(value, timedelta):
        return value
    if isinstance(value, (int, float)):
        return timedelta(seconds=float(value))
    if isinstance(value, str):
        text = value.strip().lower()
        seconds = 0.0
        position = 0
        for match in _DURATION_TERM.finditer(text):
            if match.start() != position:
                break
            seconds += float(match.group(1)) * _DURATION_UNITS[match.group(2)]
            position = match.end()
        if text and position == len(text):
            return timedelta(seconds=seconds)
    raise ValueError(
        f"invalid duration {value!r}; use seconds (300) or units like "
        f"'30s', '5m', '1h6m'"
    )


class RetryConfig(_Base):
    """Retry policy for transient provider failures (``ProviderTemporaryError``)."""

    attempts: int = Field(default=3, ge=1)
    backoff_seconds: float = Field(default=0.5, ge=0)
    max_backoff_seconds: float = Field(default=10.0, ge=0)
    jitter: float = Field(default=0.5, ge=0, le=1)

    @model_validator(mode="after")
    def _check_backoff(self) -> "RetryConfig":
        if self.max_backoff_seconds < self.backoff_seconds:
            raise ValueError("max_backoff_seconds must be >= backoff_seconds")
        return self


class StateConfig(_Base):
    """Record-state cache: skips redundant DNS calls between cycles."""

    backend: Literal["memory", "file"] = "memory"
    force_refresh: timedelta | None = Field(default=timedelta(hours=1))
    path: str | None = None

    @field_validator("force_refresh", mode="before")
    @classmethod
    def _parse_force_refresh(cls, value: object) -> timedelta | None:
        if isinstance(value, bool):
            raise ValueError(f"invalid force_refresh {value!r}: bool is not a duration")
        if value is None:
            return None
        if isinstance(value, (int, float)) and value == 0:
            return None
        if isinstance(value, str) and value.strip().lower() in ("0", "0s"):
            return None
        result = parse_duration(value)
        return None if result == timedelta(0) else result


class AgentConfig(_Base):
    interval: timedelta = timedelta(minutes=5)
    retry: RetryConfig = Field(default_factory=RetryConfig)
    state: StateConfig = Field(default_factory=StateConfig)

    @field_validator("interval", mode="before")
    @classmethod
    def _parse_interval(cls, value: object) -> timedelta:
        return parse_duration(value)


class Config(_Base):
    agent: AgentConfig = Field(default_factory=AgentConfig)
    ip_providers: dict[str, ProviderInstance] = Field(default_factory=dict)
    dns_providers: dict[str, ProviderInstance] = Field(default_factory=dict)
    secrets_providers: dict[str, ProviderInstance] = Field(default_factory=dict)
    ip_discovery: IpDiscovery = Field(default_factory=IpDiscovery)
    records: tuple[RecordConfig, ...] = ()

    @model_validator(mode="after")
    def _check_references(self) -> "Config":
        for i, record in enumerate(self.records):
            if record.dns_provider not in self.dns_providers:
                raise ValueError(
                    f"records[{i}] references unknown dns_provider "
                    f"{record.dns_provider!r}"
                )

        for family, discovery in (
            ("ipv4", self.ip_discovery.ipv4),
            ("ipv6", self.ip_discovery.ipv6),
        ):
            if discovery is None:
                continue
            for provider_id in discovery.providers:
                if provider_id not in self.ip_providers:
                    raise ValueError(
                        f"ip_discovery.{family} references unknown "
                        f"ip_provider {provider_id!r}"
                    )

        return self