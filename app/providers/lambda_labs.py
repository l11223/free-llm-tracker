"""Lambda Labs provider plugin."""

import logging
import os

import requests

from app.models import ModelRecord
from app.name_resolver import NameResolver
from app.providers.base import BaseProvider, ProviderMeta, load_name_resolver

logger = logging.getLogger(__name__)

LAMBDA_IGNORED_MODELS = {"lfm-40b-vllm", "hermes3-405b-fp8-128k"}


class LambdaLabsProvider(BaseProvider):
    """Fetches models from the Lambda Labs API."""

    def __init__(self, name_resolver: NameResolver | None = None):
        self._resolver = name_resolver

    def get_meta(self) -> ProviderMeta:
        return ProviderMeta(
            name="Lambda Labs",
            url="https://lambdalabs.com",
            description="Trial credit models on Lambda Labs",
            category="trial",
            required_env_vars=["LAMBDA_API_KEY"],
        )

    def fetch_models(self) -> list[ModelRecord]:
        meta = self.get_meta()
        api_key = os.environ["LAMBDA_API_KEY"]
        logger.info("Fetching Lambda Labs models...")
        r = requests.get(
            "https://api.lambdalabs.com/v1/models",
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=15,
        )
        r.raise_for_status()
        models = r.json()["data"]
        logger.info("Fetched %d models from Lambda Labs", len(models))

        ret: list[ModelRecord] = []
        for model in models:
            if model["id"] in LAMBDA_IGNORED_MODELS:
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
                )
            )
        ret.sort(key=lambda m: m.name)
        return ret


def _build_provider() -> LambdaLabsProvider:
    return LambdaLabsProvider(name_resolver=load_name_resolver())


provider = _build_provider()
