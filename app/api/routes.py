"""API route definitions for the Free LLM Tracker App."""

import logging
from typing import Optional

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import JSONResponse

from app.cache import DataCache
from app.registry import ProviderRegistry

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api")

# These are set during app startup via init_routes()
_cache: DataCache | None = None
_registry: ProviderRegistry | None = None


def init_routes(cache: DataCache, registry: ProviderRegistry) -> None:
    """Inject shared cache and registry instances into the router."""
    global _cache, _registry
    _cache = cache
    _registry = registry


def _require_cache() -> DataCache:
    if _cache is None:
        raise HTTPException(status_code=503, detail="Service not initialized yet")
    return _cache


def _require_registry() -> ProviderRegistry:
    if _registry is None:
        raise HTTPException(status_code=503, detail="Service not initialized yet")
    return _registry


@router.get("/models")
def get_models(
    provider: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
):
    """Return cached models with optional filtering."""
    cache = _require_cache()
    models = cache.get_all_models()

    if not models:
        return JSONResponse(
            status_code=503,
            content={"detail": "No model data available. Please try again later."},
        )

    results = [m.to_dict() for m in models]

    if provider:
        results = [m for m in results if m["provider_name"] == provider]

    if search:
        term = search.lower()
        results = [
            m for m in results
            if term in m["name"].lower() or term in m["id"].lower()
        ]

    if category:
        results = [m for m in results if m["category"] == category]

    return results


@router.get("/providers")
def get_providers():
    """Return metadata for all registered providers."""
    registry = _require_registry()
    providers = registry.get_all()
    return [
        {
            "name": p.get_meta().name,
            "url": p.get_meta().url,
            "description": p.get_meta().description,
            "category": p.get_meta().category,
        }
        for p in providers
    ]


@router.post("/refresh")
def refresh():
    """Trigger a manual data refresh for all providers."""
    cache = _require_cache()
    registry = _require_registry()
    results = registry.refresh_all(cache)
    return {"results": results}


@router.get("/status")
def get_status():
    """Return the last refresh time and status for each provider."""
    cache = _require_cache()
    return cache.get_provider_status()


@router.post("/generate-readme")
def generate_readme():
    """Generate README.md content from current cache data."""
    cache = _require_cache()
    from app.readme_generator import ReadmeGenerator

    generator = ReadmeGenerator(cache)
    content = generator.generate()
    return {"content": content}
