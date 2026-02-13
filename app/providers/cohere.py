"""Cohere provider plugin."""

import json
import logging
import os

import requests

from app.models import ModelRecord
from app.name_resolver import NameResolver
from app.providers.base import BaseProvider, ProviderMeta, load_name_resolver

logger = logging.getLogger(__name__)


class CohereProvider(BaseProvider):
    """Fetches chat models from the Cohere API."""

    def __init__(self, name_resolver: NameResolver | None = None):
        self._resolver = name_resolver

    def get_meta(self) -> ProviderMeta:
        return ProviderMeta(
            name="Cohere",
            url="https://cohere.com",
            description="Free chat models on Cohere",
            category="free",
            required_env_vars=["COHERE_API_KEY"],
        )

    def fetch_models(self) -> list[ModelRecord]:
        meta = self.get_meta()
        api_key = os.environ["COHERE_API_KEY"]
        logger.info("Fetching Cohere models...")
        headers = {
            "accept": "application/json",
            "Authorization": f"Bearer {api_key}",
        }
        params: dict = {}
        all_models: list[dict] = []
        page = 1

        try:
            while True:
                response = requests.get(
                    "https://api.cohere.com/v1/models",
                    headers=headers,
                    params=params or None,
                    timeout=10,
                )
                response.raise_for_status()
                payload = response.json()
                models = payload.get("models", [])
                logger.info("Fetched %d models from Cohere (page %d)", len(models), page)
                all_models.extend(models)
                next_token = payload.get("next_page_token")
                if not next_token:
                    break
                params["page_token"] = next_token
                page += 1
        except requests.exceptions.RequestException as exc:
            logger.error("Error fetching Cohere models: %s", exc)
            return []
        except json.JSONDecodeError as exc:
            logger.error("Error decoding Cohere API response: %s", exc)
            return []

        ret: list[ModelRecord] = []
        for model in all_models:
            model_id = model.get("name")
            if not model_id:
                continue
            if model.get("is_deprecated"):
                logger.debug("Skipping deprecated Cohere model %s", model_id)
                continue
            endpoints = set(model.get("endpoints") or []) | set(
                model.get("default_endpoints") or []
            )
            if "chat" not in endpoints:
                logger.debug("Skipping non-chat Cohere model %s", model_id)
                continue
            name = self._resolver.resolve(model_id) if self._resolver else model_id
            ret.append(
                ModelRecord(
                    id=model_id,
                    name=name,
                    provider_name=meta.name,
                    provider_url=meta.url,
                    category=meta.category,
                )
            )

        logger.info("Found %d Cohere chat models", len(ret))
        ret.sort(key=lambda m: m.name)
        return ret


def _build_provider() -> CohereProvider:
    return CohereProvider(name_resolver=load_name_resolver())


provider = _build_provider()
