"""Unit tests for BaseProvider, ProviderMeta, and ProviderRegistry."""

import os
from unittest.mock import patch

import pytest

from app.cache import DataCache, ProviderCacheEntry
from app.models import ModelRecord
from app.providers.base import BaseProvider, ProviderMeta
from app.registry import ProviderRegistry


# -------------------------------------------------------------------
# Helpers
# -------------------------------------------------------------------

def _make_model(id: str = "m1", provider: str = "Test") -> ModelRecord:
    return ModelRecord(
        id=id,
        name=f"Model {id}",
        provider_name=provider,
        provider_url="https://example.com",
        category="free",
    )


class FakeProvider(BaseProvider):
    """A concrete provider for testing."""

    def __init__(self, name: str = "FakeProvider", env_vars: list[str] | None = None,
                 models: list[ModelRecord] | None = None, should_fail: bool = False):
        self._name = name
        self._env_vars = env_vars or []
        self._models = models or [_make_model(provider=name)]
        self._should_fail = should_fail

    def get_meta(self) -> ProviderMeta:
        return ProviderMeta(
            name=self._name,
            url="https://example.com",
            description=f"{self._name} provider",
            category="free",
            required_env_vars=self._env_vars,
        )

    def fetch_models(self) -> list[ModelRecord]:
        if self._should_fail:
            raise RuntimeError(f"{self._name} fetch failed")
        return self._models


# -------------------------------------------------------------------
# ProviderMeta
# -------------------------------------------------------------------

class TestProviderMeta:
    def test_default_env_vars_empty(self):
        meta = ProviderMeta(name="X", url="https://x.com", description="x", category="free")
        assert meta.required_env_vars == []

    def test_fields(self):
        meta = ProviderMeta(
            name="Test", url="https://test.com", description="desc",
            category="trial", required_env_vars=["KEY"],
        )
        assert meta.name == "Test"
        assert meta.category == "trial"
        assert meta.required_env_vars == ["KEY"]


# -------------------------------------------------------------------
# BaseProvider
# -------------------------------------------------------------------

class TestBaseProvider:
    def test_cannot_instantiate_abstract(self):
        with pytest.raises(TypeError):
            BaseProvider()  # type: ignore[abstract]

    def test_concrete_subclass(self):
        p = FakeProvider()
        meta = p.get_meta()
        assert meta.name == "FakeProvider"
        models = p.fetch_models()
        assert len(models) == 1


# -------------------------------------------------------------------
# ProviderRegistry.register / get_by_name
# -------------------------------------------------------------------

class TestRegistryRegister:
    def test_register_and_get_by_name(self):
        reg = ProviderRegistry()
        p = FakeProvider(name="Alpha")
        reg.register(p)
        assert reg.get_by_name("Alpha") is p

    def test_get_by_name_missing(self):
        reg = ProviderRegistry()
        assert reg.get_by_name("Nope") is None

    def test_register_multiple(self):
        reg = ProviderRegistry()
        reg.register(FakeProvider(name="A"))
        reg.register(FakeProvider(name="B"))
        assert reg.get_by_name("A") is not None
        assert reg.get_by_name("B") is not None


# -------------------------------------------------------------------
# ProviderRegistry.get_all (env var filtering)
# -------------------------------------------------------------------

class TestRegistryGetAll:
    def test_all_returned_when_no_env_vars_required(self):
        reg = ProviderRegistry()
        reg.register(FakeProvider(name="A"))
        reg.register(FakeProvider(name="B"))
        assert len(reg.get_all()) == 2

    def test_skips_provider_with_missing_env_var(self):
        reg = ProviderRegistry()
        reg.register(FakeProvider(name="NeedsKey", env_vars=["MISSING_KEY_XYZ"]))
        reg.register(FakeProvider(name="NoKey"))
        providers = reg.get_all()
        names = [p.get_meta().name for p in providers]
        assert "NoKey" in names
        assert "NeedsKey" not in names

    def test_includes_provider_when_env_var_present(self):
        reg = ProviderRegistry()
        reg.register(FakeProvider(name="HasKey", env_vars=["TEST_REGISTRY_KEY"]))
        with patch.dict(os.environ, {"TEST_REGISTRY_KEY": "val"}):
            providers = reg.get_all()
        names = [p.get_meta().name for p in providers]
        assert "HasKey" in names

    def test_empty_registry(self):
        reg = ProviderRegistry()
        assert reg.get_all() == []

    class TestRegistryGetRegistered:
        def test_returns_all_providers_regardless_of_env_vars(self):
            reg = ProviderRegistry()
            reg.register(FakeProvider(name="A"))
            reg.register(FakeProvider(name="B", env_vars=["MISSING_KEY_XYZ"]))
            registered = reg.get_registered()
            names = [p.get_meta().name for p in registered]
            assert sorted(names) == ["A", "B"]

        def test_empty_registry(self):
            reg = ProviderRegistry()
            assert reg.get_registered() == []




# -------------------------------------------------------------------
# ProviderRegistry.refresh_all
# -------------------------------------------------------------------

class TestRegistryRefreshAll:
    def test_successful_refresh(self, tmp_path):
        cache = DataCache(cache_dir=str(tmp_path))
        reg = ProviderRegistry()
        models = [_make_model("x", "P1")]
        reg.register(FakeProvider(name="P1", models=models))

        results = reg.refresh_all(cache)
        assert results["P1"] == "success"
        cached = cache.get_models_by_provider("P1")
        assert len(cached) == 1
        assert cached[0].id == "x"

    def test_failed_provider_preserves_old_data(self, tmp_path):
        cache = DataCache(cache_dir=str(tmp_path))
        # Seed old data
        from datetime import datetime, timezone
        old_entry = ProviderCacheEntry(
            provider_name="Fail",
            models=[_make_model("old", "Fail")],
            last_refresh=datetime(2024, 1, 1, tzinfo=timezone.utc),
            status="success",
        )
        cache.update_provider(old_entry)

        reg = ProviderRegistry()
        reg.register(FakeProvider(name="Fail", should_fail=True))

        results = reg.refresh_all(cache)
        assert results["Fail"].startswith("error:")
        # Old model data preserved
        cached = cache.get_models_by_provider("Fail")
        assert len(cached) == 1
        assert cached[0].id == "old"

    def test_fault_isolation(self, tmp_path):
        """One failing provider should not affect others."""
        cache = DataCache(cache_dir=str(tmp_path))
        reg = ProviderRegistry()
        reg.register(FakeProvider(name="Good", models=[_make_model("g1", "Good")]))
        reg.register(FakeProvider(name="Bad", should_fail=True))

        results = reg.refresh_all(cache)
        assert results["Good"] == "success"
        assert results["Bad"].startswith("error:")
        assert len(cache.get_models_by_provider("Good")) == 1

    def test_refresh_updates_status_on_error(self, tmp_path):
        cache = DataCache(cache_dir=str(tmp_path))
        reg = ProviderRegistry()
        reg.register(FakeProvider(name="Err", should_fail=True))

        reg.refresh_all(cache)
        statuses = cache.get_provider_status()
        err_status = next(s for s in statuses if s["provider_name"] == "Err")
        assert err_status["status"] == "error"
        assert err_status["error_message"] is not None

    def test_refresh_empty_registry(self, tmp_path):
        cache = DataCache(cache_dir=str(tmp_path))
        reg = ProviderRegistry()
        results = reg.refresh_all(cache)
        assert results == {}

    def test_concurrent_multiple_providers(self, tmp_path):
        """Verify multiple providers are refreshed concurrently."""
        cache = DataCache(cache_dir=str(tmp_path))
        reg = ProviderRegistry()
        for i in range(5):
            name = f"Provider{i}"
            reg.register(FakeProvider(name=name, models=[_make_model(f"m{i}", name)]))

        results = reg.refresh_all(cache)
        assert len(results) == 5
        assert all(v == "success" for v in results.values())
        assert len(cache.get_all_models()) == 5


# -------------------------------------------------------------------
# ProviderRegistry.auto_discover
# -------------------------------------------------------------------

class TestRegistryAutoDiscover:
    def test_discover_nonexistent_package(self):
        reg = ProviderRegistry()
        reg.auto_discover("nonexistent.package.xyz")  # should not raise
        assert reg.get_all() == []
