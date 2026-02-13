"""Google AI Studio provider plugin.

Uses the GCP Cloud Quotas API to fetch rate limits for Gemini models.
The model list is hardcoded but configurable.
"""

import logging
import os
from collections import defaultdict

from app.models import ModelRecord
from app.name_resolver import NameResolver
from app.providers.base import BaseProvider, ProviderMeta, load_name_resolver

logger = logging.getLogger(__name__)

# Default hardcoded model list (id -> display name, quota key)
DEFAULT_GEMINI_MODELS = [
    {"id": "gemini-3-flash-preview", "name": "Gemini 3 Flash", "quota_key": "gemini-3-flash"},
    {"id": "gemini-2.5-flash", "name": "Gemini 2.5 Flash", "quota_key": "gemini-2.5-flash"},
    {"id": "gemini-2.5-flash-lite", "name": "Gemini 2.5 Flash-Lite", "quota_key": "gemini-2.5-flash-lite"},
    {"id": "gemma-3-27b-it", "name": "Gemma 3 27B Instruct", "quota_key": "gemma-3-27b"},
    {"id": "gemma-3-12b-it", "name": "Gemma 3 12B Instruct", "quota_key": "gemma-3-12b"},
    {"id": "gemma-3-4b-it", "name": "Gemma 3 4B Instruct", "quota_key": "gemma-3-4b"},
    {"id": "gemma-3-1b-it", "name": "Gemma 3 1B Instruct", "quota_key": "gemma-3-1b"},
]


class GoogleAIProvider(BaseProvider):
    """Fetches quota limits for Google AI Studio (Gemini) models via GCP Cloud Quotas API."""

    def __init__(
        self,
        name_resolver: NameResolver | None = None,
        model_list: list[dict] | None = None,
    ):
        self._resolver = name_resolver
        self._model_list = model_list or DEFAULT_GEMINI_MODELS

    def get_meta(self) -> ProviderMeta:
        return ProviderMeta(
            name="Google AI Studio",
            url="https://aistudio.google.com",
            description="Free tier Gemini models via Google AI Studio",
            category="free",
            required_env_vars=["GCP_PROJECT_ID"],
        )

    def _fetch_quota_limits(self) -> dict[str, dict]:
        """Fetch quota limits from GCP Cloud Quotas API."""
        from google.cloud import cloudquotas_v1

        project_id = os.environ["GCP_PROJECT_ID"]
        client = cloudquotas_v1.CloudQuotasClient()
        request = cloudquotas_v1.ListQuotaInfosRequest(
            parent=f"projects/{project_id}/locations/global/services/generativelanguage.googleapis.com"
        )
        pager = client.list_quota_infos(request=request)

        models: dict[str, dict] = defaultdict(dict)
        for quota in pager:
            if (
                quota.metric
                == "generativelanguage.googleapis.com/generate_content_free_tier_input_token_count"
            ):
                for dimension in quota.dimensions_infos:
                    if dimension.details.value == -1:
                        continue
                    models[dimension.dimensions.get("model")][
                        f"tokens/{quota.refresh_interval}"
                    ] = dimension.details.value
            elif (
                quota.metric
                == "generativelanguage.googleapis.com/generate_content_free_tier_requests"
            ):
                for dimension in quota.dimensions_infos:
                    if dimension.details.value == -1:
                        continue
                    models[dimension.dimensions.get("model")][
                        f"requests/{quota.refresh_interval}"
                    ] = dimension.details.value
        return dict(models)

    def fetch_models(self) -> list[ModelRecord]:
        meta = self.get_meta()
        logger.info("Fetching Gemini limits...")
        quota_limits = self._fetch_quota_limits()
        logger.debug("Quota limits: %s", quota_limits)

        ret: list[ModelRecord] = []
        for model_def in self._model_list:
            limits = quota_limits.get(model_def["quota_key"], {})
            ret.append(
                ModelRecord(
                    id=model_def["id"],
                    name=model_def["name"],
                    provider_name=meta.name,
                    provider_url=meta.url,
                    category=meta.category,
                    limits=limits if limits else None,
                )
            )
        return ret


def _build_provider() -> GoogleAIProvider:
    return GoogleAIProvider(name_resolver=load_name_resolver())


provider = _build_provider()
