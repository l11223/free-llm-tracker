"""Unit tests for the DataCache and ProviderCacheEntry classes."""

import json
import os
from datetime import datetime, timezone

import pytest

from app.cache import DataCache, ProviderCacheEntry
from app.models import ModelRecord


def _make_model(id: str = "model-1", provider: str = "TestProvider") -> ModelRecord:
    return ModelRecord(
        id=id,
        name=f"Model {id}",
        provider_name=provider,
        provider_url="https://example.com",
        category="free",
    )


def _make_entry(
    provider: str = "TestProvider",
    models: list[ModelRecord] | None = None,
    status: str = "success",
) -> ProviderCacheEntry:
    return ProviderCacheEntry(
        provider_name=provider,
        models=models or [_make_model(provider=provider)],
        last_refresh=datetime(2024, 1, 15, 10, 30, 0, tzinfo=timezone.utc),
        status=status,
        error_message=None if status == "success" else "some error",
    )


# -------------------------------------------------------------------
# ProviderCacheEntry serialization
# -------------------------------------------------------------------

class TestProviderCacheEntry:
    def test_to_dict_roundtrip(self):
        entry = _make_entry()
        data = entry.to_dict()
        restored = ProviderCacheEntry.from_dict(data)
        assert restored.provider_name == entry.provider_name
        assert restored.status == entry.status
        assert restored.error_message == entry.error_message
        assert len(restored.models) == len(entry.models)
        assert restored.models[0].id == entry.models[0].id

    def test_to_dict_structure(self):
        entry = _make_entry()
        data = entry.to_dict()
        assert "provider_name" in data
        assert "last_refresh" in data
        assert "status" in data
        assert "models" in data
        assert isinstance(data["models"], list)


# -------------------------------------------------------------------
# DataCache in-memory operations
# -------------------------------------------------------------------

class TestDataCacheInMemory:
    def test_empty_cache_returns_no_models(self, tmp_path):
        cache = DataCache(cache_dir=str(tmp_path))
        assert cache.get_all_models() == []

    def test_update_and_get_all_models(self, tmp_path):
        cache = DataCache(cache_dir=str(tmp_path))
        entry = _make_entry(provider="P1", models=[_make_model("m1", "P1"), _make_model("m2", "P1")])
        cache.update_provider(entry)
        models = cache.get_all_models()
        assert len(models) == 2
        assert {m.id for m in models} == {"m1", "m2"}

    def test_get_models_by_provider(self, tmp_path):
        cache = DataCache(cache_dir=str(tmp_path))
        cache.update_provider(_make_entry(provider="A", models=[_make_model("a1", "A")]))
        cache.update_provider(_make_entry(provider="B", models=[_make_model("b1", "B")]))
        assert len(cache.get_models_by_provider("A")) == 1
        assert cache.get_models_by_provider("A")[0].id == "a1"
        assert cache.get_models_by_provider("C") == []

    def test_update_replaces_previous_entry(self, tmp_path):
        cache = DataCache(cache_dir=str(tmp_path))
        cache.update_provider(_make_entry(provider="P", models=[_make_model("old", "P")]))
        cache.update_provider(_make_entry(provider="P", models=[_make_model("new", "P")]))
        models = cache.get_models_by_provider("P")
        assert len(models) == 1
        assert models[0].id == "new"

    def test_get_provider_status(self, tmp_path):
        cache = DataCache(cache_dir=str(tmp_path))
        cache.update_provider(_make_entry(provider="P1"))
        cache.update_provider(_make_entry(provider="P2", status="error"))
        statuses = cache.get_provider_status()
        assert len(statuses) == 2
        names = {s["provider_name"] for s in statuses}
        assert names == {"P1", "P2"}
        error_status = next(s for s in statuses if s["provider_name"] == "P2")
        assert error_status["status"] == "error"


# -------------------------------------------------------------------
# DataCache disk persistence
# -------------------------------------------------------------------

class TestDataCachePersistence:
    def test_persist_creates_json_file(self, tmp_path):
        cache = DataCache(cache_dir=str(tmp_path))
        cache.update_provider(_make_entry(provider="MyProvider"))
        filepath = tmp_path / "MyProvider.json"
        assert filepath.exists()
        data = json.loads(filepath.read_text(encoding="utf-8"))
        assert data["provider_name"] == "MyProvider"

    def test_load_from_disk(self, tmp_path):
        # Write via one cache instance
        cache1 = DataCache(cache_dir=str(tmp_path))
        entry = _make_entry(provider="Loaded", models=[_make_model("x", "Loaded")])
        cache1.update_provider(entry)

        # Load via a fresh instance
        cache2 = DataCache(cache_dir=str(tmp_path))
        cache2.load_from_disk()
        models = cache2.get_models_by_provider("Loaded")
        assert len(models) == 1
        assert models[0].id == "x"

    def test_load_skips_corrupt_files(self, tmp_path):
        (tmp_path / "bad.json").write_text("not valid json", encoding="utf-8")
        cache = DataCache(cache_dir=str(tmp_path))
        cache.load_from_disk()
        assert cache.get_all_models() == []

    def test_load_skips_non_json_files(self, tmp_path):
        (tmp_path / ".gitkeep").write_text("", encoding="utf-8")
        cache = DataCache(cache_dir=str(tmp_path))
        cache.load_from_disk()
        assert cache.get_all_models() == []

    def test_load_nonexistent_dir(self, tmp_path):
        cache = DataCache(cache_dir=str(tmp_path / "nope"))
        cache.load_from_disk()  # should not raise
        assert cache.get_all_models() == []

    def test_multiple_providers_persist_and_load(self, tmp_path):
        cache1 = DataCache(cache_dir=str(tmp_path))
        cache1.update_provider(_make_entry(provider="A", models=[_make_model("a1", "A")]))
        cache1.update_provider(_make_entry(provider="B", models=[_make_model("b1", "B")]))

        cache2 = DataCache(cache_dir=str(tmp_path))
        cache2.load_from_disk()
        assert len(cache2.get_all_models()) == 2
        assert len(cache2.get_models_by_provider("A")) == 1
        assert len(cache2.get_models_by_provider("B")) == 1
