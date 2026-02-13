"""Chutes provider plugin."""

import logging

import requests

from app.models import ModelRecord
from app.name_resolver import NameResolver
from app.providers.base import BaseProvider, ProviderMeta, load_name_resolver

logger = logging.getLogger(__name__)


class ChutesProvider(BaseProvider):
    """Fetches free models from the Chutes.ai API."""

    def __init__(self, name_resolver: NameResolver | None = None):
        self._resolver = name_resolver

    def get_meta(self) -> ProviderMeta:
        return ProviderMeta(
            name="Chutes",
            url="https://chutes.ai",
            description="Free models on Chutes.ai",
            category="free",
            required_env_vars=[],
        )

    def fetch_models(self) -> list[ModelRecord]:
        meta = self.get_meta()
        logger.info("Fetching Chutes models...")
        r = requests.get(
            "https://api.chutes.ai/chutes/?include_public=true&limit=1000",
            headers={"Content-Type": "application/json"},
            timeout=15,
        )
        r.raise_for_status()
        models = r.json()["items"]
        logger.info("Fetched %d models from Chutes", len(models))

        ret: list[ModelRecord] = []
        for model in models:
            price_info = model.get("current_estimated_price", {})
            if price_info.get("per_million_tokens", {}).get("usd", 1) == 0:
                model_name = model.get("name", "Unknown model")
                name = self._resolver.resolve(model_name) if self._resolver else model_name
                ret.append(
                    ModelRecord(
                        id=model_name,
                        name=name,
                        provider_name=meta.name,
                        provider_url=meta.url,
                        category=meta.category,
                        extra={"description": model.get("tagline", "")},
                    )
                )

        logger.info("Found %d free models from Chutes", len(ret))
        ret.sort(key=lambda m: m.name)
        return ret


def _build_provider() -> ChutesProvider:
    return ChutesProvider(name_resolver=load_name_resolver())


provider = _build_provider()
