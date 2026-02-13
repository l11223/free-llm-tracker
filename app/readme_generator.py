"""README generator for the Free LLM Tracker App.

Uses Jinja2 templates to generate a Markdown README from cached model data,
replacing the previous hardcoded Markdown string concatenation approach.
"""

import os
import re

from jinja2 import Environment, FileSystemLoader

from app.cache import DataCache
from app.models import ModelRecord


def _slugify(text: str) -> str:
    """Convert a heading text to a GitHub-compatible anchor slug."""
    slug = text.lower()
    slug = re.sub(r"[^\w\s-]", "", slug)
    slug = re.sub(r"[\s]+", "-", slug)
    return slug


def _generate_toc(markdown: str) -> str:
    """Generate a Table of Contents from ## and ### headings in markdown.

    Returns a markdown-formatted TOC string with links to each heading.
    """
    toc_lines: list[str] = []
    for line in markdown.splitlines():
        if line.startswith("### "):
            # Extract text, stripping markdown link syntax if present
            raw = line[4:].strip()
            display = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", raw)
            slug = _slugify(display)
            toc_lines.append(f"  - [{display}](#{slug})")
        elif line.startswith("## "):
            raw = line[3:].strip()
            display = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", raw)
            slug = _slugify(display)
            toc_lines.append(f"- [{display}](#{slug})")
    return "\n".join(toc_lines)


class ReadmeGenerator:
    """Generates README.md content from cached model data using Jinja2 templates."""

    def __init__(self, cache: DataCache, template_dir: str | None = None):
        if template_dir is None:
            template_dir = os.path.join(os.path.dirname(__file__), "templates")
        self._cache = cache
        self._env = Environment(
            loader=FileSystemLoader(template_dir),
            keep_trailing_newline=True,
            trim_blocks=True,
            lstrip_blocks=True,
        )

    def generate(self) -> str:
        """Generate the full README.md content from current cache data."""
        models = self._cache.get_all_models()

        free_providers = self._group_by_provider(models, "free")
        trial_providers = self._group_by_provider(models, "trial")

        template = self._env.get_template("readme.md.j2")

        # First pass: render with a placeholder for the TOC
        toc_marker = "<!-- TOC_PLACEHOLDER -->"
        body = template.render(
            free_providers=free_providers,
            trial_providers=trial_providers,
            toc_placeholder=toc_marker,
        )

        # Second pass: generate TOC from rendered headings and replace marker
        toc = _generate_toc(body)
        return body.replace(toc_marker, toc)

    @staticmethod
    def _group_by_provider(
        models: list[ModelRecord], category: str
    ) -> list[dict]:
        """Group models by provider for a given category, preserving order."""
        providers: dict[str, dict] = {}
        for m in models:
            if m.category != category:
                continue
            if m.provider_name not in providers:
                providers[m.provider_name] = {
                    "name": m.provider_name,
                    "url": m.provider_url,
                    "models": [],
                }
            providers[m.provider_name]["models"].append(m)
        return list(providers.values())
