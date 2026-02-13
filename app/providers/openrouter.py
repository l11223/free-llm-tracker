"""OpenRouter provider plugin."""

import logging

import requests

from app.models import ModelRecord
from app.name_resolver import NameResolver
from app.providers.base import BaseProvider, ProviderMeta, load_name_resolver

logger = logging.getLogger(__name__)

OPENROUTER_IGNORED_MODELS = {
    "google/gemini-exp-1121:free",
    "google/learnlm-1.5-pro-experimental:free",
    "google/gemini-exp-1114:free",
    "google/gemini-exp-1206:free",
    "google/gemini-2.0-flash-exp:free",
    "google/gemini-2.0-flash-thinking-exp:free",
    "google/gemini-2.0-flash-thinking-exp-1219:free",
    "google/gemini-flash-1.5-exp:free",
    "google/gemini-2.0-pro-exp-02-05:free",
}


class OpenRouterProvider(BaseProvider):
    """Fetches free models from the OpenRouter API."""

    def __init__(self, name_resolver: NameResolver | None = None):
        self._resolver = name_resolver

    def get_meta(self) -> ProviderMeta:
        return ProviderMeta(
            name="OpenRouter",
            url="https://openrouter.ai",
            description="Free models available on OpenRouter",
            category="free",
            required_env_vars=[],
        )

    def fetch_models(self) -> list[ModelRecord]:
        meta = self.get_meta()
        logger.info("Fetching OpenRouter models...")
        r = requests.get(
            "https://openrouter.ai/api/v1/models",
            headers={"Content-Type": "application/json"},
            timeout=15,
        )
        r.raise_for_status()
        models = r.json()["data"]
        logger.info("Fetched %d models from OpenRouter", len(models))

        ret: list[ModelRecord] = []
        for model in models:
            pricing = float(model.get("pricing", {}).get("completion", "1")) + float(
                model.get("pricing", {}).get("prompt", "1")
            )
            if pricing != 0:
                continue
            if ":free" not in model["id"]:
                continue
            if model["id"].lower() in OPENROUTER_IGNORED_MODELS:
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
                    limits={"requests/minute": 20, "requests/day": 50},
                )
            )
        ret.sort(key=lambda m: m.name)
        return ret


def _build_provider() -> OpenRouterProvider:
    return OpenRouterProvider(name_resolver=load_name_resolver())


provider = _build_provider()
