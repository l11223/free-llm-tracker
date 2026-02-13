"""Scaleway Generative APIs provider plugin."""

import logging
import os

import requests

from app.models import ModelRecord
from app.name_resolver import NameResolver
from app.providers.base import BaseProvider, ProviderMeta, load_name_resolver

logger = logging.getLogger(__name__)


class ScalewayProvider(BaseProvider):
    """Fetches models from the Scaleway Generative APIs."""

    def __init__(self, name_resolver: NameResolver | None = None):
        self._resolver = name_resolver

    def get_meta(self) -> ProviderMeta:
        return ProviderMeta(
            name="Scaleway Generative APIs",
            url="https://console.scaleway.com/generative-api/models",
            description="Trial credit models on Scaleway Generative APIs",
            category="trial",
            required_env_vars=["SCALEWAY_API_KEY"],
        )

    def fetch_models(self) -> list[ModelRecord]:
        meta = self.get_meta()
        api_key = os.environ["SCALEWAY_API_KEY"]
        logger.info("Fetching Scaleway models...")
        r = requests.get(
            "https://api.scaleway.ai/v1/models",
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=15,
        )
        r.raise_for_status()
        models = r.json()["data"]
        logger.info("Fetched %d models from Scaleway", len(models))

        ret: list[ModelRecord] = []
        for model in models:
            name = self._resolver.resolve(model["id"]) if self._resolver else model["id"]
            ret.append(
                ModelRecord(
                    id=model["id"],
                    name=name,
                    provider_name=meta.name,
                    provider_url=meta.url,
                    category=meta.category,
                )
            )
        ret.sort(key=lambda m: m.name)
        return ret


def _build_provider() -> ScalewayProvider:
    return ScalewayProvider(name_resolver=load_name_resolver())


provider = _build_provider()
