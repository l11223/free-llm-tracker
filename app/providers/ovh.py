"""OVH AI Endpoints provider plugin."""

import logging

import requests

from app.models import ModelRecord
from app.name_resolver import NameResolver
from app.providers.base import BaseProvider, ProviderMeta, load_name_resolver

logger = logging.getLogger(__name__)

# Public Supabase API key for OVH endpoints backend
_OVH_API_KEY = (
    "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9."
    "ewogICJyb2xlIjogImFub24iLAogICJpc3MiOiAic3VwYWJhc2UiLAogICJpYXQiOiAxNzEwNzE2NDAwLAogICJleHAiOiAxODY4NDgyODAwCn0."
    "Jty_eO4oWqLm4Lx_LfbpRW5WESXYXtT2humbBq2Pal8"
)


class OVHProvider(BaseProvider):
    """Fetches LLM models from OVH AI Endpoints."""

    def __init__(self, name_resolver: NameResolver | None = None):
        self._resolver = name_resolver

    def get_meta(self) -> ProviderMeta:
        return ProviderMeta(
            name="OVH AI Endpoints",
            url="https://endpoints.ai.cloud.ovh.net",
            description="Free LLM models on OVH AI Endpoints",
            category="free",
            required_env_vars=[],
        )

    def fetch_models(self) -> list[ModelRecord]:
        meta = self.get_meta()
        logger.info("Fetching OVH models...")
        r = requests.get(
            "https://endpoints-backend.ai.cloud.ovh.net/rest/v1/models_v2",
            params={"select": "*", "order": "id.desc", "offset": "0", "limit": "100"},
            headers={
                "accept": "*/*",
                "accept-language": "en-GB,en-US;q=0.9,en;q=0.8",
                "accept-profile": "public",
                "apikey": _OVH_API_KEY,
                "authorization": f"Bearer {_OVH_API_KEY}",
                "x-client-info": "supabase-js-web/2.39.7",
            },
            timeout=15,
        )
        r.raise_for_status()
        models = [m for m in r.json() if m.get("available") and "LLM" in m.get("category", "")]
        logger.info("Fetched %d models from OVH", len(models))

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
                    limits={"requests/minute": 12},
                )
            )
        ret.sort(key=lambda m: m.name)
        return ret


def _build_provider() -> OVHProvider:
    return OVHProvider(name_resolver=load_name_resolver())


provider = _build_provider()
