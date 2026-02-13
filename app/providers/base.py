"""Base provider interface for the Free LLM Tracker App.

All provider plugins must subclass BaseProvider and implement
get_meta() and fetch_models().
"""

import json
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from app.models import ModelRecord
from app.name_resolver import NameResolver

logger = logging.getLogger(__name__)

_NAME_MAPPING_PATH = "data/name_mapping.json"


@dataclass
class ProviderMeta:
    """Metadata describing a provider plugin."""

    name: str  # e.g. "OpenRouter"
    url: str  # e.g. "https://openrouter.ai"
    description: str  # short description
    category: str  # "free" or "trial"
    required_env_vars: list[str] = field(default_factory=list)


class BaseProvider(ABC):
    """Abstract base class for provider plugins."""

    @abstractmethod
    def get_meta(self) -> ProviderMeta:
        """Return provider metadata."""
        ...

    @abstractmethod
    def fetch_models(self) -> list[ModelRecord]:
        """Fetch models from this provider and return a list of ModelRecord."""
        ...


def load_name_resolver(path: str = _NAME_MAPPING_PATH) -> NameResolver | None:
    """Load a shared NameResolver from the default mapping file.

    Returns None if the file cannot be read.
    """
    try:
        return NameResolver.load_from_file(path)
    except Exception:
        logger.warning("Could not load %s, name resolution disabled", path)
        return None
