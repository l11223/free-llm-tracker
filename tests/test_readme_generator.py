"""Tests for the ReadmeGenerator and related utilities."""

import os
import tempfile

import pytest

from app.cache import DataCache, ProviderCacheEntry
from app.models import ModelRecord
from app.readme_generator import ReadmeGenerator, _generate_toc, _slugify
from datetime import datetime, timezone


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_cache_with_models() -> DataCache:
    """Create a DataCache populated with sample models for testing."""
    cache = DataCache(cache_dir=tempfile.mkdtemp())

    free_models = [
        ModelRecord(
            id="model-a",
            name="Model A",
            provider_name="FreeProvider",
            provider_url="https://free.example.com",
            category="free",
            limits={"requests/minute": 10},
        ),
        ModelRecord(
            id="model-b",
            name="Model B",
            provider_name="FreeProvider",
            provider_url="https://free.example.com",
            category="free",
        ),
    ]
    cache.update_provider(
        ProviderCacheEntry(
            provider_name="FreeProvider",
            models=free_models,
            last_refresh=datetime.now(timezone.utc),
            status="success",
        )
    )

    trial_models = [
        ModelRecord(
            id="trial-1",
            name="Trial Model 1",
            provider_name="TrialProvider",
            provider_url="https://trial.example.com",
            category="trial",
        ),
    ]
    cache.update_provider(
        ProviderCacheEntry(
            provider_name="TrialProvider",
            models=trial_models,
            last_refresh=datetime.now(timezone.utc),
            status="success",
        )
    )

    return cache


# ---------------------------------------------------------------------------
# _slugify tests
# ---------------------------------------------------------------------------

class TestSlugify:
    def test_simple_text(self):
        assert _slugify("Free Providers") == "free-providers"

    def test_strips_special_chars(self):
        assert _slugify("Inference.net") == "inferencenet"

    def test_preserves_hyphens(self):
        assert _slugify("Google AI Studio") == "google-ai-studio"


# ---------------------------------------------------------------------------
# _generate_toc tests
# ---------------------------------------------------------------------------

class TestGenerateToc:
    def test_extracts_h2_and_h3(self):
        md = "## Section One\n\nSome text\n\n### Sub A\n\n### Sub B\n\n## Section Two\n"
        toc = _generate_toc(md)
        assert "- [Section One](#section-one)" in toc
        assert "  - [Sub A](#sub-a)" in toc
        assert "  - [Sub B](#sub-b)" in toc
        assert "- [Section Two](#section-two)" in toc

    def test_strips_link_syntax(self):
        md = "### [OpenRouter](https://openrouter.ai)\n"
        toc = _generate_toc(md)
        assert "  - [OpenRouter](#openrouter)" in toc

    def test_empty_markdown(self):
        assert _generate_toc("") == ""


# ---------------------------------------------------------------------------
# ReadmeGenerator tests
# ---------------------------------------------------------------------------

class TestReadmeGenerator:
    def test_generate_contains_header(self):
        cache = _make_cache_with_models()
        gen = ReadmeGenerator(cache)
        result = gen.generate()
        assert "# Free LLM API resources" in result

    def test_generate_contains_free_providers_section(self):
        cache = _make_cache_with_models()
        gen = ReadmeGenerator(cache)
        result = gen.generate()
        assert "## Free Providers" in result
        assert "### [FreeProvider](https://free.example.com)" in result

    def test_generate_contains_trial_providers_section(self):
        cache = _make_cache_with_models()
        gen = ReadmeGenerator(cache)
        result = gen.generate()
        assert "## Providers with trial credits" in result
        assert "### [TrialProvider](https://trial.example.com)" in result

    def test_generate_lists_model_names(self):
        cache = _make_cache_with_models()
        gen = ReadmeGenerator(cache)
        result = gen.generate()
        assert "- Model A" in result
        assert "- Model B" in result
        assert "- Trial Model 1" in result

    def test_generate_includes_toc(self):
        cache = _make_cache_with_models()
        gen = ReadmeGenerator(cache)
        result = gen.generate()
        # TOC should contain links to the provider sections
        assert "[FreeProvider](#freeprovider)" in result
        assert "[TrialProvider](#trialprovider)" in result

    def test_generate_empty_cache(self):
        cache = DataCache(cache_dir=tempfile.mkdtemp())
        gen = ReadmeGenerator(cache)
        result = gen.generate()
        assert "# Free LLM API resources" in result
        # Should still have section headers even with no models
        assert "## Free Providers" in result

    def test_toc_placeholder_is_replaced(self):
        cache = _make_cache_with_models()
        gen = ReadmeGenerator(cache)
        result = gen.generate()
        assert "<!-- TOC_PLACEHOLDER -->" not in result


# ---------------------------------------------------------------------------
# API endpoint test
# ---------------------------------------------------------------------------

class TestGenerateReadmeAPI:
    def test_post_generate_readme(self):
        from fastapi.testclient import TestClient
        from app.main import app, cache
        from app.api.routes import init_routes
        from app.registry import ProviderRegistry

        # Ensure routes are initialized with the shared cache
        init_routes(cache, ProviderRegistry())

        # Populate the shared cache with test data
        cache.update_provider(
            ProviderCacheEntry(
                provider_name="APITestProvider",
                models=[
                    ModelRecord(
                        id="api-model",
                        name="API Test Model",
                        provider_name="APITestProvider",
                        provider_url="https://api-test.example.com",
                        category="free",
                    ),
                ],
                last_refresh=datetime.now(timezone.utc),
                status="success",
            )
        )

        client = TestClient(app, raise_server_exceptions=False)
        response = client.post("/api/generate-readme")
        assert response.status_code == 200
        data = response.json()
        assert "content" in data
        assert "# Free LLM API resources" in data["content"]
        assert "API Test Model" in data["content"]
