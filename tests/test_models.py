"""Unit tests for ModelRecord data model."""

import pytest

from app.models import ModelRecord


class TestModelRecordCreation:
    def test_create_with_all_fields(self):
        record = ModelRecord(
            id="meta-llama/llama-3-8b:free",
            name="Llama 3 8B",
            provider_name="OpenRouter",
            provider_url="https://openrouter.ai",
            category="free",
            limits={"requests/minute": 20},
            extra={"context_length": 8192},
        )
        assert record.id == "meta-llama/llama-3-8b:free"
        assert record.name == "Llama 3 8B"
        assert record.provider_name == "OpenRouter"
        assert record.provider_url == "https://openrouter.ai"
        assert record.category == "free"
        assert record.limits == {"requests/minute": 20}
        assert record.extra == {"context_length": 8192}

    def test_create_with_defaults(self):
        record = ModelRecord(
            id="model-1",
            name="Model One",
            provider_name="TestProvider",
            provider_url="https://example.com",
            category="trial",
        )
        assert record.limits is None
        assert record.extra is None


class TestModelRecordSerialization:
    def test_to_dict(self):
        record = ModelRecord(
            id="model-1",
            name="Model One",
            provider_name="TestProvider",
            provider_url="https://example.com",
            category="free",
            limits={"requests/minute": 10},
            extra=None,
        )
        d = record.to_dict()
        assert d == {
            "id": "model-1",
            "name": "Model One",
            "provider_name": "TestProvider",
            "provider_url": "https://example.com",
            "category": "free",
            "limits": {"requests/minute": 10},
            "extra": None,
        }

    def test_from_dict(self):
        data = {
            "id": "model-2",
            "name": "Model Two",
            "provider_name": "AnotherProvider",
            "provider_url": "https://another.com",
            "category": "trial",
            "limits": None,
            "extra": {"note": "beta"},
        }
        record = ModelRecord.from_dict(data)
        assert record.id == "model-2"
        assert record.name == "Model Two"
        assert record.extra == {"note": "beta"}

    def test_roundtrip(self):
        original = ModelRecord(
            id="test/model:free",
            name="Test Model",
            provider_name="Provider",
            provider_url="https://provider.com",
            category="free",
            limits={"requests/day": 100},
            extra={"version": "1.0"},
        )
        restored = ModelRecord.from_dict(original.to_dict())
        assert restored == original

    def test_from_dict_missing_optional_fields(self):
        data = {
            "id": "model-3",
            "name": "Model Three",
            "provider_name": "Provider",
            "provider_url": "https://provider.com",
            "category": "free",
        }
        record = ModelRecord.from_dict(data)
        assert record.limits is None
        assert record.extra is None

    def test_from_dict_missing_required_field_raises(self):
        with pytest.raises(KeyError):
            ModelRecord.from_dict({"id": "x", "name": "X"})

    def test_invalid_category_raises(self):
        with pytest.raises(ValueError, match="Invalid category"):
            ModelRecord(
                id="m1",
                name="M",
                provider_name="P",
                provider_url="https://p.com",
                category="invalid",
            )

    def test_repr(self):
        record = ModelRecord(
            id="model-1",
            name="Model One",
            provider_name="TestProvider",
            provider_url="https://example.com",
            category="free",
        )
        r = repr(record)
        assert "model-1" in r
        assert "Model One" in r
        assert "TestProvider" in r
