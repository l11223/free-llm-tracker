"""Tests for the CLI entry point."""

import os
import sys
import tempfile
from datetime import datetime, timezone
from unittest.mock import patch

import pytest

from app.cache import DataCache, ProviderCacheEntry
from app.models import ModelRecord


def _make_populated_cache(cache_dir: str) -> DataCache:
    """Create and persist a cache with sample data."""
    cache = DataCache(cache_dir=cache_dir)
    cache.update_provider(
        ProviderCacheEntry(
            provider_name="TestProvider",
            models=[
                ModelRecord(
                    id="test-model",
                    name="Test Model",
                    provider_name="TestProvider",
                    provider_url="https://test.example.com",
                    category="free",
                ),
            ],
            last_refresh=datetime.now(timezone.utc),
            status="success",
        )
    )
    return cache


class TestCLIGenerateReadme:
    def test_generate_readme_writes_file(self, tmp_path):
        cache_dir = str(tmp_path / "cache")
        os.makedirs(cache_dir, exist_ok=True)
        _make_populated_cache(cache_dir)

        output_path = str(tmp_path / "output.md")

        with patch("cli.CACHE_DIR", cache_dir):
            from cli import generate_readme
            import argparse

            args = argparse.Namespace(output=output_path)
            generate_readme(args)

        assert os.path.exists(output_path)
        content = open(output_path, "r", encoding="utf-8").read()
        assert "# Free LLM API resources" in content
        assert "Test Model" in content

    def test_generate_readme_default_output(self, tmp_path):
        cache_dir = str(tmp_path / "cache")
        os.makedirs(cache_dir, exist_ok=True)
        _make_populated_cache(cache_dir)

        output_path = str(tmp_path / "README.md")

        with patch("cli.CACHE_DIR", cache_dir):
            from cli import generate_readme
            import argparse

            args = argparse.Namespace(output=output_path)
            generate_readme(args)

        assert os.path.exists(output_path)

    def test_generate_readme_empty_cache_warns(self, tmp_path, capsys):
        cache_dir = str(tmp_path / "empty_cache")
        os.makedirs(cache_dir, exist_ok=True)

        output_path = str(tmp_path / "output.md")

        with patch("cli.CACHE_DIR", cache_dir):
            from cli import generate_readme
            import argparse

            args = argparse.Namespace(output=output_path)
            generate_readme(args)

        captured = capsys.readouterr()
        assert "cache is empty" in captured.err
