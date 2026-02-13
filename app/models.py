"""Data models for the Free LLM Tracker App."""

from dataclasses import dataclass

VALID_CATEGORIES = {"free", "trial"}


@dataclass
class ModelRecord:
    """Standardized model data record.

    Represents a single LLM model with provider information,
    rate limits, and optional extra metadata.
    """

    id: str
    name: str
    provider_name: str
    provider_url: str
    category: str
    limits: dict[str, int] | None = None
    extra: dict | None = None

    def __post_init__(self) -> None:
        if self.category not in VALID_CATEGORIES:
            raise ValueError(
                f"Invalid category '{self.category}', must be one of {VALID_CATEGORIES}"
            )

    def __repr__(self) -> str:
        return f"ModelRecord(id={self.id!r}, name={self.name!r}, provider={self.provider_name!r})"

    def to_dict(self) -> dict:
        """Serialize this ModelRecord to a plain dictionary."""
        return {
            "id": self.id,
            "name": self.name,
            "provider_name": self.provider_name,
            "provider_url": self.provider_url,
            "category": self.category,
            "limits": self.limits,
            "extra": self.extra,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "ModelRecord":
        """Deserialize a ModelRecord from a dictionary."""
        return cls(
            id=data["id"],
            name=data["name"],
            provider_name=data["provider_name"],
            provider_url=data["provider_url"],
            category=data["category"],
            limits=data.get("limits"),
            extra=data.get("extra"),
        )
