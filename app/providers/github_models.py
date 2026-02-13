"""GitHub Models provider plugin."""

import json
import logging
import time

import requests

from app.models import ModelRecord
from app.providers.base import BaseProvider, ProviderMeta

logger = logging.getLogger(__name__)


class GitHubModelsProvider(BaseProvider):
    """Fetches models from the GitHub Models marketplace."""

    def get_meta(self) -> ProviderMeta:
        return ProviderMeta(
            name="GitHub Models",
            url="https://github.com/marketplace/models",
            description="Models available on GitHub Models marketplace",
            category="free",
            required_env_vars=[],
        )

    def fetch_models(self) -> list[ModelRecord]:
        meta = self.get_meta()
        logger.info("Fetching GitHub models...")
        all_models_data: list[dict] = []
        page = 1
        total_pages = 1

        while page <= total_pages:
            try:
                url = f"https://github.com/marketplace?type=models&page={page}"
                logger.info("Fetching from %s", url)
                r = requests.get(
                    url,
                    headers={
                        "Accept": "application/json",
                        "Content-Type": "application/json",
                        "x-requested-with": "XMLHttpRequest",
                    },
                )
                r.raise_for_status()
                data = r.json()

                current_page_models = data.get("results", [])
                if not current_page_models:
                    logger.info("No models found on page %d. Stopping.", page)
                    break

                all_models_data.extend(current_page_models)
                total_pages = data.get("totalPages", 0)
                logger.info(
                    "Fetched page %d/%d. Found %d models on this page.",
                    page,
                    total_pages,
                    len(current_page_models),
                )

                if page >= total_pages:
                    break
                page += 1
                time.sleep(0.5)

            except requests.exceptions.RequestException as e:
                logger.error("Error fetching GitHub models on page %d: %s", page, e)
                if hasattr(r, "status_code") and r.status_code == 404 and page == 1:
                    return []
                elif hasattr(r, "status_code") and r.status_code == 404:
                    break
                break
            except json.JSONDecodeError as e:
                logger.error("Error decoding JSON from GitHub models API on page %d: %s", page, e)
                break

        logger.info("Fetched a total of %d models from GitHub.", len(all_models_data))
        ret: list[ModelRecord] = []
        for model_data in all_models_data:
            if (
                isinstance(model_data, dict)
                and "name" in model_data
                and "friendly_name" in model_data
            ):
                ret.append(
                    ModelRecord(
                        id=model_data["name"],
                        name=model_data["friendly_name"],
                        provider_name=meta.name,
                        provider_url=meta.url,
                        category=meta.category,
                    )
                )
            else:
                logger.warning("Skipping malformed model data: %s", model_data)

        ret.sort(key=lambda m: m.name)
        return ret


provider = GitHubModelsProvider()
