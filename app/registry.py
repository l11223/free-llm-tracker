"""Provider registry for discovering, registering, and refreshing providers."""

import importlib
import logging
import os
import pkgutil
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone

from app.cache import DataCache, ProviderCacheEntry
from app.providers.base import BaseProvider

logger = logging.getLogger(__name__)


class ProviderRegistry:
    """Central registry that manages all provider plugins."""

    def __init__(self):
        self._providers: dict[str, BaseProvider] = {}

    def register(self, provider: BaseProvider) -> None:
        """Register a provider plugin."""
        meta = provider.get_meta()
        self._providers[meta.name] = provider
        logger.info("Registered provider: %s", meta.name)

    def auto_discover(self, package: str) -> None:
        """Auto-discover and register all BaseProvider subclasses in a package.

        Imports every module in the given package and registers any
        BaseProvider subclass instances found via a module-level
        ``provider`` attribute or by instantiating concrete subclasses.
        """
        try:
            pkg = importlib.import_module(package)
        except ModuleNotFoundError:
            logger.error("Package %s not found for auto-discovery.", package)
            return

        pkg_path = getattr(pkg, "__path__", None)
        if pkg_path is None:
            logger.warning("Package %s has no __path__, skipping discovery.", package)
            return

        for importer, modname, ispkg in pkgutil.iter_modules(pkg_path):
            full_name = f"{package}.{modname}"
            try:
                mod = importlib.import_module(full_name)
            except Exception:
                logger.warning("Failed to import module %s", full_name, exc_info=True)
                continue

            # Look for a module-level `provider` attribute first
            provider_instance = getattr(mod, "provider", None)
            if isinstance(provider_instance, BaseProvider):
                self.register(provider_instance)

    def get_all(self) -> list[BaseProvider]:
        """Return all registered providers whose required env vars are present."""
        result: list[BaseProvider] = []
        for provider in self._providers.values():
            meta = provider.get_meta()
            missing = [v for v in meta.required_env_vars if v not in os.environ]
            if missing:
                logger.warning(
                    "Skipping provider %s: missing env vars %s",
                    meta.name,
                    missing,
                )
                continue
            result.append(provider)
        return result
    def get_registered(self) -> list[BaseProvider]:
        """Return all registered providers regardless of env var status."""
        return list(self._providers.values())



    def get_by_name(self, name: str) -> BaseProvider | None:
        """Look up a provider by name."""
        return self._providers.get(name)

    def refresh_all(self, cache: DataCache) -> dict[str, str]:
        """Concurrently refresh all configured providers and update the cache.

        Returns a dict mapping provider name to status string ("success" or "error: ...").
        """
        providers = self.get_all()
        results: dict[str, str] = {}

        def _fetch(provider: BaseProvider) -> tuple[str, list, str | None]:
            meta = provider.get_meta()
            try:
                models = provider.fetch_models()
                return meta.name, models, None
            except Exception as exc:
                logger.error(
                    "Provider %s failed to fetch models: %s",
                    meta.name,
                    exc,
                    exc_info=True,
                )
                return meta.name, [], str(exc)

        with ThreadPoolExecutor() as executor:
            futures = {executor.submit(_fetch, p): p for p in providers}
            for future in as_completed(futures):
                name, models, error = future.result()
                provider = self._providers[name]
                meta = provider.get_meta()

                if error is None:
                    entry = ProviderCacheEntry(
                        provider_name=name,
                        models=models,
                        last_refresh=datetime.now(timezone.utc),
                        status="success",
                    )
                    cache.update_provider(entry)
                    results[name] = "success"
                else:
                    # Preserve old model data on failure (requirement 3.3)
                    old_models = cache.get_models_by_provider(name)
                    entry = ProviderCacheEntry(
                        provider_name=name,
                        models=old_models,
                        last_refresh=datetime.now(timezone.utc),
                        status="error",
                        error_message=error,
                    )
                    cache.update_provider(entry)
                    results[name] = f"error: {error}"

        return results
