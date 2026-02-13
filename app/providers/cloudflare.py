"""Cloudflare Workers AI provider plugin."""

import logging
import os

import requests

from app.models import ModelRecord
from app.name_resolver import NameResolver
from app.providers.base import BaseProvider, ProviderMeta, load_name_resolver

logger = logging.getLogger(__name__)


class CloudflareProvider(BaseProvider):
    """Fetches text generation models from Cloudflare Workers AI."""

    def __init__(self, name_resolver: NameResolver | None = None):
        self._resolver = name_resolver

    def get_meta(self) -> ProviderMeta:
        return ProviderMeta(
            name="Cloudflare Workers AI",
            url="https://developers.cloudflare.com/workers-ai",
            description="Free text generation models on Cloudflare Workers AI",
            category="free",
            required_env_vars=["CLOUDFLARE_ACCOUNT_ID", "CLOUDFLARE_API_KEY"],
        )

    def fetch_models(self) -> list[ModelRecord]:
        meta = self.get_meta()
        account_id = os.environ["CLOUDFLARE_ACCOUNT_ID"]
        api_key = os.environ["CLOUDFLARE_API_KEY"]
        logger.info("Fetching Cloudflare models...")
        r = requests.get(
            f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/models/search?search=Text+Generation",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            timeout=15,
        )
        r.raise_for_status()
        models = r.json()["result"]
        logger.info("Fetched %d models from Cloudflare", len(models))

        ret: list[ModelRecord] = []
        for model in models:
            name = self._resolver.resolve(model["name"]) if self._resolver else model["name"]
            ret.append(
                ModelRecord(
                    id=model["name"],
                    name=name,
                    provider_name=meta.name,
                    provider_url=meta.url,
                    category=meta.category,
                )
            )
        ret.sort(key=lambda m: m.name)
        return ret


def _build_provider() -> CloudflareProvider:
    return CloudflareProvider(name_resolver=load_name_resolver())


provider = _build_provider()
