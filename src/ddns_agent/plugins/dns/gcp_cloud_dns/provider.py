import asyncio
from contextlib import contextmanager
from typing import Any

from collections.abc import Mapping

from ddns_agent.plugins.context import provider_context
from ddns_agent.plugins.dns.base import DNSRecord
from ddns_agent.plugins.dns.gcp_cloud_dns.config import GcpCloudDnsConfig
from ddns_agent.plugins.exceptions import (
    ProviderConfigurationError,
    ProviderResponseError,
    ProviderTemporaryError,
)


class GcpCloudDnsProvider:
    """Manage records in a Google Cloud DNS managed zone.

    google-cloud-dns is a synchronous client, so every blocking call runs in a
    worker thread via ``asyncio.to_thread``. The library is an optional
    dependency (the ``gcp`` extra), imported lazily; the client is built on
    first use.
    """

    def __init__(self, config: GcpCloudDnsConfig) -> None:
        self._config = config
        self._client: Any = None
        self._auth_principal: str | None = None

    def log_context(self) -> Mapping[str, object]:
        return provider_context(
            principal=self._auth_principal,
            auth="credentials_file" if self._config.credentials_file else "adc",
        )

    async def get_record(
        self, *, zone: str, name: str, record_type: str
    ) -> DNSRecord | None:
        return await asyncio.to_thread(
            self._get_record_sync, zone, _fqdn(name), record_type
        )

    async def set_record(self, record: DNSRecord) -> None:
        await asyncio.to_thread(self._set_record_sync, record)

    async def close(self) -> None:
        return None

    # -- blocking workers (run via asyncio.to_thread) ----------------------

    def _get_record_sync(
        self, zone_name: str, name: str, record_type: str
    ) -> DNSRecord | None:
        client = self._get_client()
        with _translate_errors():
            zone = client.zone(zone_name)
            rrset = _find_rrset(zone, name, record_type)

        if rrset is None:
            return None
        return DNSRecord(
            zone=zone_name,
            name=rrset.name,
            record_type=rrset.record_type,
            values=tuple(rrset.rrdatas),
            ttl=rrset.ttl,
        )

    def _set_record_sync(self, record: DNSRecord) -> None:
        client = self._get_client()
        name = _fqdn(record.name)
        with _translate_errors():
            zone = client.zone(record.zone)
            # Cloud DNS has no in-place update: replace = delete old + add new,
            # atomically in one change.
            existing = _find_rrset(zone, name, record.record_type)
            changes = zone.changes()
            if existing is not None:
                changes.delete_record_set(existing)
            changes.add_record_set(
                zone.resource_record_set(
                    name, record.record_type, record.ttl, list(record.values)
                )
            )
            changes.create()

    # -- client ------------------------------------------------------------

    def _get_client(self) -> Any:
        if self._client is not None:
            return self._client

        try:
            from google.cloud import dns
        except ImportError as exc:
            raise ProviderConfigurationError(
                "The 'gcp' DNS backend requires google-cloud-dns; install it "
                "with the 'gcp' extra: pip install 'ddns-agent[gcp]'"
            ) from exc

        from google.auth.exceptions import GoogleAuthError

        try:
            if self._config.credentials_file:
                from google.oauth2 import service_account

                credentials = service_account.Credentials.from_service_account_file(
                    self._config.credentials_file
                )
                self._client = dns.Client(
                    project=self._config.project, credentials=credentials
                )
            else:
                self._client = dns.Client(project=self._config.project)
        except (GoogleAuthError, OSError, ValueError) as exc:
            raise ProviderConfigurationError(
                f"GCP Cloud DNS credentials error: {exc}"
            ) from exc

        # Cache the authenticated principal for log context. Service-account
        # credentials (a key file, or ADC on GCE/GKE) expose the email; user ADC
        # does not, so principal stays None and only the auth method is logged.
        active = credentials if self._config.credentials_file else getattr(
            self._client, "_credentials", None
        )
        self._auth_principal = getattr(active, "service_account_email", None)

        return self._client


def _fqdn(name: str) -> str:
    return name if name.endswith(".") else f"{name}."


def _find_rrset(zone: Any, name: str, record_type: str) -> Any:
    for rrset in zone.list_resource_record_sets():
        if rrset.name == name and rrset.record_type == record_type:
            return rrset
    return None


@contextmanager
def _translate_errors() -> Any:
    from google.api_core import exceptions as gexc

    try:
        yield
    except (
        gexc.ServiceUnavailable,
        gexc.TooManyRequests,
        gexc.DeadlineExceeded,
        gexc.InternalServerError,
        gexc.GatewayTimeout,
    ) as exc:
        raise ProviderTemporaryError(f"GCP Cloud DNS request failed: {exc}") from exc
    except gexc.NotFound as exc:
        raise ProviderConfigurationError(
            f"GCP Cloud DNS zone or record not found: {exc}"
        ) from exc
    except gexc.GoogleAPICallError as exc:
        raise ProviderResponseError(f"GCP Cloud DNS error: {exc}") from exc