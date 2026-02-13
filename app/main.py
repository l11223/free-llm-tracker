"""FastAPI application entry point for the Free LLM Tracker App."""

import logging
import os
from collections import OrderedDict
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from app.api.routes import init_routes, router as api_router
from app.cache import DataCache
from app.config import CACHE_DIR
from app.registry import ProviderRegistry
from app.scheduler import start_scheduler, stop_scheduler

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

# Shared instances
cache = DataCache(cache_dir=CACHE_DIR)
registry = ProviderRegistry()

templates = Jinja2Templates(
    directory=os.path.join(os.path.dirname(__file__), "templates")
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown logic."""
    # --- Startup ---
    logger.info("Loading cache from disk...")
    cache.load_from_disk()

    logger.info("Auto-discovering providers...")
    registry.auto_discover("app.providers")

    # --- Startup environment variable validation ---
    all_providers = registry.get_registered()
    available = []
    skipped = []
    for provider in all_providers:
        meta = provider.get_meta()
        missing = [v for v in meta.required_env_vars if v not in os.environ]
        if missing:
            logger.warning(
                "Provider %s: missing env vars %s — will be skipped",
                meta.name,
                missing,
            )
            skipped.append(meta.name)
        else:
            available.append(meta.name)

    logger.info(
        "Provider validation complete: %d available, %d skipped",
        len(available),
        len(skipped),
    )
    if available:
        logger.info("Available providers: %s", ", ".join(sorted(available)))
    if skipped:
        logger.warning("Skipped providers: %s", ", ".join(sorted(skipped)))

    logger.info("Injecting cache and registry into API routes...")
    init_routes(cache, registry)

    logger.info("Starting scheduler...")
    start_scheduler(registry, cache)

    logger.info("Application startup complete.")
    yield

    # --- Shutdown ---
    stop_scheduler()
    logger.info("Application shutdown complete.")


app = FastAPI(
    title="Free LLM Tracker",
    description="Track free and trial LLM model offerings across providers.",
    lifespan=lifespan,
)

app.include_router(api_router)


@app.get("/", response_class=HTMLResponse)
def index(request: Request):
    """Render the homepage with all models grouped by provider."""
    models = cache.get_all_models()
    statuses = {s["provider_name"]: s for s in cache.get_provider_status()}

    # Group models by provider, preserving insertion order
    grouped: OrderedDict[str, dict] = OrderedDict()
    for model in models:
        pname = model.provider_name
        if pname not in grouped:
            status_entry = statuses.get(pname, {})
            grouped[pname] = {
                "url": model.provider_url,
                "category": model.category,
                "last_refresh": status_entry.get("last_refresh"),
                "models": [],
            }
        grouped[pname]["models"].append(model)

    provider_names = sorted(grouped.keys())

    return templates.TemplateResponse(
        "index.html",
        {
            "request": request,
            "grouped_models": grouped,
            "provider_names": provider_names,
        },
    )
