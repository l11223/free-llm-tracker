"""SambaNova provider plugin."""

import logging

import requests

from app.models import ModelRecord
from app.providers.base import BaseProvider, ProviderMeta

logger = logging.getLogger(__name__)


class SambaNovaProvider(BaseProvider):
    """Fetches models from the SambaNova Cloud pricing API."""

    def get_meta(self) -> ProviderMeta:
        return ProviderMeta(
            name="SambaNova Cloud",
            url="https://cloud.sambanova.ai/",
            description="Trial credit models on SambaNova Cloud",
            category="trial",
            required_env_vars=[],
        )

    def fetch_models(self) -> list[ModelRecord]:
        meta = self.get_meta()
        logger.info("Fetching SambaNova models...")
        r = requests.get("https://cloud.sambanova.ai/api/pricing", timeout=15)
        r.raise_for_status()
        models = r.json()["prices"]
        logger.info("Fetched %d models from SambaNova", len(models))

        ret: list[ModelRecord] = []
        for model in models:
            ret.append(
                ModelRecord(
                    id=model["model_id"],
                    name=model["model_name"] or model["model_id"],
                    provider_name=meta.name,
                    provider_url=meta.url,
                    category=meta.category,
                )
            )
        ret.sort(key=lambda m: m.name)
        return ret


provider = SambaNovaProvider()
