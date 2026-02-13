"""CLI entry point for the Free LLM Tracker App.

Usage:
    python cli.py generate-readme            # writes to README.md
    python cli.py generate-readme --output out.md  # writes to custom path
    python cli.py list-providers             # list all registered providers
"""

import argparse
import sys

from app.cache import DataCache
from app.config import CACHE_DIR
from app.readme_generator import ReadmeGenerator


def generate_readme(args: argparse.Namespace) -> None:
    """Load cache from disk, generate README, and write to file."""
    cache = DataCache(cache_dir=CACHE_DIR)
    cache.load_from_disk()

    models = cache.get_all_models()
    if not models:
        print("Warning: cache is empty. Run a data refresh first.", file=sys.stderr)

    generator = ReadmeGenerator(cache)
    content = generator.generate()

    output_path = args.output
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(content)
    print(f"README written to {output_path}")


def list_providers(args: argparse.Namespace) -> None:
    """List all registered providers and their status."""
    from app.registry import ProviderRegistry

    registry = ProviderRegistry()
    registry.auto_discover("app.providers")

    cache = DataCache(cache_dir=CACHE_DIR)
    cache.load_from_disk()
    statuses = {s["provider_name"]: s for s in cache.get_provider_status()}

    for provider in registry.get_registered():
        meta = provider.get_meta()
        status = statuses.get(meta.name)
        cached_count = len(cache.get_models_by_provider(meta.name))
        env_ok = all(v in __import__("os").environ for v in meta.required_env_vars)

        print(f"  {meta.name} ({meta.category})")
        print(f"    URL: {meta.url}")
        print(f"    Env vars: {'OK' if env_ok else 'MISSING ' + str(meta.required_env_vars)}")
        print(f"    Cached models: {cached_count}")
        if status:
            print(f"    Last refresh: {status['last_refresh']} ({status['status']})")
        print()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Free LLM Tracker CLI",
    )
    subparsers = parser.add_subparsers(dest="command")

    readme_parser = subparsers.add_parser(
        "generate-readme",
        help="Generate README.md from cached model data",
    )
    readme_parser.add_argument(
        "--output",
        default="README.md",
        help="Output file path (default: README.md)",
    )
    readme_parser.set_defaults(func=generate_readme)

    providers_parser = subparsers.add_parser(
        "list-providers",
        help="List all registered providers and their cache status",
    )
    providers_parser.set_defaults(func=list_providers)

    args = parser.parse_args()
    if not hasattr(args, "func"):
        parser.print_help()
        sys.exit(1)

    args.func(args)


if __name__ == "__main__":
    main()
