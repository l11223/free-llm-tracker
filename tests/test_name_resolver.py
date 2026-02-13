"""Unit tests for NameResolver."""

import json
import os
import tempfile

from app.name_resolver import NameResolver


class TestNameResolver:
    def setup_method(self):
        self.mapping = {
            "meta-llama/llama-3-8b:free": "Llama 3 8B",
            "google/gemma-7b-it:free": "Gemma 7B Instruct",
            "Mixtral-8x7B-32768": "Mixtral 8x7B",
        }
        self.resolver = NameResolver(self.mapping)

    def test_resolve_known_id(self):
        assert self.resolver.resolve("meta-llama/llama-3-8b:free") == "Llama 3 8B"

    def test_resolve_case_insensitive(self):
        assert self.resolver.resolve("META-LLAMA/LLAMA-3-8B:FREE") == "Llama 3 8B"
        assert self.resolver.resolve("mixtral-8x7b-32768") == "Mixtral 8x7B"

    def test_resolve_unknown_returns_original_id(self):
        result = self.resolver.resolve("unknown/model-id")
        assert result == "unknown/model-id"

    def test_unknown_id_tracked(self):
        self.resolver.resolve("unknown/model-1")
        self.resolver.resolve("unknown/model-2")
        unknowns = self.resolver.get_unknown_ids()
        assert unknowns == {"unknown/model-1", "unknown/model-2"}

    def test_known_id_not_tracked(self):
        self.resolver.resolve("meta-llama/llama-3-8b:free")
        assert self.resolver.get_unknown_ids() == set()

    def test_get_unknown_ids_returns_copy(self):
        self.resolver.resolve("unknown/x")
        ids1 = self.resolver.get_unknown_ids()
        ids1.add("injected")
        assert "injected" not in self.resolver.get_unknown_ids()

    def test_empty_mapping(self):
        resolver = NameResolver({})
        assert resolver.resolve("any-id") == "any-id"
        assert resolver.get_unknown_ids() == {"any-id"}

    def test_len(self):
        assert len(self.resolver) == 3

    def test_load_from_file(self):
        mapping = {"model-a": "Model A", "model-b": "Model B"}
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            json.dump(mapping, f)
            path = f.name
        try:
            resolver = NameResolver.load_from_file(path)
            assert len(resolver) == 2
            assert resolver.resolve("model-a") == "Model A"
        finally:
            os.unlink(path)
