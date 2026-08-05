import asyncio
import json
import os
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Protocol

import platformdirs
import structlog

logger = structlog.get_logger(__name__)

_KEY_SEP = "\x1f"
_STATE_VERSION = 1


@dataclass(frozen=True, slots=True)
class RecordState:
    values: tuple[str, ...]   # value(s) last confirmed live in DNS
    confirmed_at: datetime    # timezone-aware UTC instant of that confirmation


def state_key(provider_name: str, zone: str, name: str, record_type: str) -> str:
    return _KEY_SEP.join((provider_name, zone, name, record_type))


class StateStore(Protocol):
    def get(self, key: str) -> RecordState | None: ...
    def put(self, key: str, state: RecordState) -> None: ...
    def prune(self, live_keys: set[str]) -> None: ...
    async def flush(self) -> None: ...
    async def close(self) -> None: ...


class InMemoryStateStore:
    """StateStore holding entries for the process lifetime only."""

    def __init__(self) -> None:
        self._data: dict[str, RecordState] = {}

    def get(self, key: str) -> RecordState | None:
        return self._data.get(key)

    def put(self, key: str, state: RecordState) -> None:
        self._data[key] = state

    def prune(self, live_keys: set[str]) -> None:
        for key in list(self._data):
            if key not in live_keys:
                del self._data[key]

    async def flush(self) -> None:
        return None

    async def close(self) -> None:
        return None


class FileStateStore(InMemoryStateStore):
    """StateStore backed by a versioned JSON file, written atomically.

    Inherits get/put/prune; adds load-on-open and a flush that replaces the
    file atomically off the event loop.
    """

    def __init__(self, path: Path, data: dict[str, RecordState] | None = None) -> None:
        super().__init__()
        self._path = path
        if data is not None:
            self._data.update(data)

    @classmethod
    async def open(cls, path: Path) -> "FileStateStore":
        data = await asyncio.to_thread(cls._load, path)
        return cls(path, data)

    @staticmethod
    def _load(path: Path) -> dict[str, RecordState]:
        try:
            raw = json.loads(path.read_text())
        except FileNotFoundError:
            return {}
        except (json.JSONDecodeError, OSError) as exc:
            logger.warning("state.load_failed", path=str(path), error=str(exc))
            return {}
        if raw.get("version") != _STATE_VERSION:
            logger.warning(
                "state.load_failed", path=str(path),
                reason="version", found=raw.get("version"),
            )
            return {}
        out: dict[str, RecordState] = {}
        for key, entry in raw.get("records", {}).items():
            try:
                out[key] = RecordState(
                    values=tuple(entry["values"]),
                    confirmed_at=datetime.fromisoformat(entry["confirmed_at"]),
                )
            except (KeyError, TypeError, ValueError):
                continue
        logger.debug("state.loaded", path=str(path), count=len(out))
        return out

    async def flush(self) -> None:
        await asyncio.to_thread(self._write)

    def _write(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "version": _STATE_VERSION,
            "records": {
                key: {
                    "values": list(state.values),
                    "confirmed_at": state.confirmed_at.isoformat(),
                }
                for key, state in self._data.items()
            },
        }
        tmp = self._path.with_suffix(self._path.suffix + ".tmp")
        tmp.write_text(json.dumps(payload, indent=2))
        os.replace(tmp, self._path)

    async def close(self) -> None:
        await self.flush()


def resolve_state_path(explicit: str | None) -> Path:
    if explicit:
        return Path(explicit)
    state_dir = os.environ.get("STATE_DIRECTORY")
    if state_dir:
        return Path(state_dir.split(":")[0]) / "state.json"
    return Path(platformdirs.user_state_dir("ddns-agent")) / "state.json"


async def build_state_store(config) -> StateStore:
    if getattr(config, "backend", "memory") == "file":
        return await FileStateStore.open(resolve_state_path(config.path))
    return InMemoryStateStore()
