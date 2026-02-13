"""Name resolver for mapping model IDs to human-readable display names."""

import json
import logging

logger = logging.getLogger(__name__)


class NameResolver:
    """Maps provider model IDs to human-readable display names.

    Uses a case-insensitive lookup. Unknown IDs are returned as-is
    and tracked for later inspection.
    """

    def __init__(self, mapping: dict[str, str]):
        self._mapping = {k.lower(): v for k, v in mapping.items()}
        self._unknown_ids: set[str] = set()

    @classmethod
    def load_from_file(cls, path: str) -> "NameResolver":
        """Load a NameResolver from a JSON mapping file."""
        with open(path, "r", encoding="utf-8") as f:
            mapping = json.load(f)
        return cls(mapping)

    def __len__(self) -> int:
        return len(self._mapping)

    def resolve(self, model_id: str) -> str:
        """Resolve a model ID to its display name.

        If the ID exists in the mapping, returns the mapped name.
        Otherwise returns the original ID and records it as unknown.
        """
        name = self._mapping.get(model_id.lower())
        if name is not None:
            return name
        self._unknown_ids.add(model_id)
        logger.warning("Unknown model ID: %s", model_id)
        return model_id

    def get_unknown_ids(self) -> set[str]:
        """Return all model IDs that were not found in the mapping."""
        return set(self._unknown_ids)
