"""Data cache layer for the Free LLM Tracker App.

Stores provider model data in memory with JSON file persistence.
Each provider's cache is stored as a separate JSON file in the cache directory.
"""

import json
import logging
import os
import tempfile
import threading
from dataclasses import dataclass, field
from datetime import datetime, timezone

from app.models import ModelRecord

logger = logging.getLogger(__name__)


@dataclass
class ProviderCacheEntry:
    """Cache entry for a single provider's model data."""

    provider_name: str
    models: list[ModelRecord]
    last_refresh: datetime
    status: str  # "success" or "error"
    error_message: str | None = None

    def to_dict(self) -> dict:
        """Serialize to a dictionary suitable for JSON persistence."""
        return {
            "provider_name": self.provider_name,
            "last_refresh": self.last_refresh.isoformat(),
            "status": self.status,
            "error_message": self.error_message,
            "models": [m.to_dict() for m in self.models],
        }

    @classmethod
    def from_dict(cls, data: dict) -> "ProviderCacheEntry":
        """Deserialize from a dictionary loaded from JSON."""
        return cls(
            provider_name=data["provider_name"],
            models=[ModelRecord.from_dict(m) for m in data.get("models", [])],
            last_refresh=datetime.fromisoformat(data["last_refresh"]),
            status=data["status"],
            error_message=data.get("error_message"),
        )


class DataCache:
    """Thread-safe in-memory cache with atomic JSON file persistence.

    Each provider's data is stored as a separate JSON file
    at ``{cache_dir}/{provider_name}.json``.
    """

    def __init__(self, cache_dir: str = "data/cache"):
        self._cache_dir = cache_dir
        self._entries: dict[str, ProviderCacheEntry] = {}
        self._lock = threading.Lock()

    def get_all_models(self) -> list[ModelRecord]:
        """Return all cached models across all providers."""
        with self._lock:
            models: list[ModelRecord] = []
            for entry in self._entries.values():
                models.extend(entry.models)
            return models

    def get_models_by_provider(self, provider: str) -> list[ModelRecord]:
        """Return cached models for a specific provider."""
        with self._lock:
            entry = self._entries.get(provider)
            if entry is None:
                return []
            return list(entry.models)

    def update_provider(self, entry: ProviderCacheEntry) -> None:
        """Update cache for a single provider and persist to disk."""
        with self._lock:
            self._entries[entry.provider_name] = entry
        self._persist_provider(entry)

    def get_provider_status(self) -> list[dict]:
        """Return refresh status for each cached provider."""
        with self._lock:
            statuses: list[dict] = []
            for entry in self._entries.values():
                statuses.append(
                    {
                        "provider_name": entry.provider_name,
                        "last_refresh": entry.last_refresh.isoformat(),
                        "status": entry.status,
                        "error_message": entry.error_message,
                    }
                )
            return statuses

    def load_from_disk(self) -> None:
        """Load all provider caches from disk JSON files."""
        if not os.path.isdir(self._cache_dir):
            logger.info("Cache directory %s does not exist, skipping load.", self._cache_dir)
            return

        for filename in os.listdir(self._cache_dir):
            if not filename.endswith(".json"):
                continue
            filepath = os.path.join(self._cache_dir, filename)
            try:
                with open(filepath, "r", encoding="utf-8") as f:
                    data = json.load(f)
                entry = ProviderCacheEntry.from_dict(data)
                self._entries[entry.provider_name] = entry
                logger.info("Loaded cache for provider %s from %s", entry.provider_name, filepath)
            except (json.JSONDecodeError, KeyError, ValueError) as exc:
                logger.warning("Failed to load cache file %s: %s", filepath, exc)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _persist_provider(self, entry: ProviderCacheEntry) -> None:
        """Atomically write a single provider's cache entry to disk as JSON.

        Writes to a temporary file first, then renames to avoid partial writes.
        """
        os.makedirs(self._cache_dir, exist_ok=True)
        filepath = os.path.join(self._cache_dir, f"{entry.provider_name}.json")
        try:
            fd, tmp_path = tempfile.mkstemp(
                dir=self._cache_dir, suffix=".tmp", prefix=entry.provider_name
            )
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as f:
                    json.dump(entry.to_dict(), f, ensure_ascii=False, indent=2)
                os.replace(tmp_path, filepath)
            except BaseException:
                # Clean up temp file on any error
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass
                raise
            logger.debug("Persisted cache for %s to %s", entry.provider_name, filepath)
        except OSError as exc:
            logger.error("Failed to write cache file %s: %s", filepath, exc)
