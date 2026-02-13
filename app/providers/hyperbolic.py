"""Hyperbolic provider plugin."""

import logging
import os

import requests

from app.models import ModelRecord
from app.name_resolver import NameResolver
from app.providers.base import BaseProvider, ProviderMeta, load_name_resolver

logger = logging.getLogger(__name__)

HYPERBOLIC_IGNORED_MODELS = {
    "Wifhat",
    "FLUX.1-dev",
    "StableDiffusion",
    "Monad",
    "TTS",
    "deepseek-ai/Janus-Pro-7B",
    "test",
    "SDXL1.0-base",
    "deepseek-ai/DeepSeek-R1",
    "deepseek-ai/DeepSeek-R1-Zero",
}


class HyperbolicProvider(BaseProvider):
    """Fetches models from the Hyperbolic API."""

    def __init__(self, name_resolver: NameResolver | None = None):
        self._resolver = name_resolver

    def get_meta(self) -> ProviderMeta:
        return ProviderMeta(
            name="Hyperbolic",
            url="https://app.hyperbolic.xyz/",
            description="Trial credit models on Hyperbolic",
            category="trial",
            required_env_vars=["HYPERBOLIC_API_KEY"],
        )

    def fetch_models(self) -> list[ModelRecord]:
        meta = self.get_meta()
        api_key = os.environ["HYPERBOLIC_API_KEY"]
        logger.info("Fetching Hyperbolic models from API...")
        r = requests.get(
            "https://api.hyperbolic.xyz/v1/models",
            headers={
                "accept": "application/json",
                "authorization": f"Bearer {api_key}",
            },
            timeout=15,
        )
        r.raise_for_status()
        models = r.json()["data"]
        logger.info("Fetched %d models from Hyperbolic's API", len(models))

        ret: list[ModelRecord] = []
        for model in models:
            if model["id"] in HYPERBOLIC_IGNORED_MODELS:
                logger.debug("Ignoring model %s", model["id"])
                continue
            name = self._resolver.resolve(model["id"]) if self._resolver else model["id"]
            ret.append(
                ModelRecord(
                    id=model["id"],
                    name=name,
                    provider_name=meta.name,
                    provider_url=meta.url,
                    category=meta.category,
                    limits={"requests/minute": 60},
                )
            )
        ret.sort(key=lambda m: m.name)
        return ret


def _build_provider() -> HyperbolicProvider:
    return HyperbolicProvider(name_resolver=load_name_resolver())


provider = _build_provider()
