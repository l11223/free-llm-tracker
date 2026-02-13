"""Kluster provider plugin."""

import json
import logging

import requests

from app.models import ModelRecord
from app.providers.base import BaseProvider, ProviderMeta

logger = logging.getLogger(__name__)


class KlusterProvider(BaseProvider):
    """Fetches models from the Kluster.ai API."""

    def get_meta(self) -> ProviderMeta:
        return ProviderMeta(
            name="Kluster",
            url="https://kluster.ai",
            description="Free models on Kluster.ai",
            category="free",
            required_env_vars=[],
        )

    def fetch_models(self) -> list[ModelRecord]:
        meta = self.get_meta()
        logger.info("Fetching Kluster models...")
        try:
            r = requests.get(
                "https://api.kluster.ai/v1/models",
                headers={"Content-Type": "application/json"},
                timeout=10,
            )
            r.raise_for_status()

            response = r.json()
            if isinstance(response, dict) and "data" in response:
                models = response["data"]
            else:
                models = response

            logger.info("Fetched %d models from Kluster", len(models))

            ret: list[ModelRecord] = []
            for model in models:
                model_id = model.get("id")
                model_name = model.get("name", model_id)
                if not model_id:
                    continue
                ret.append(
                    ModelRecord(
                        id=model_id,
                        name=model_name,
                        provider_name=meta.name,
                        provider_url=meta.url,
                        category=meta.category,
                    )
                )
            ret.sort(key=lambda m: m.name)
            return ret

        except requests.exceptions.RequestException as e:
            logger.error("Error fetching Kluster models: %s", e)
            return []
        except json.JSONDecodeError as e:
            logger.error("Error decoding JSON from Kluster API: %s", e)
            return []


provider = KlusterProvider()
