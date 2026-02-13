"""Provider plugins package.

Each provider module exposes a module-level ``provider`` attribute
that is an instance of a BaseProvider subclass. The ProviderRegistry
auto-discovers these via ``auto_discover("app.providers")``.

Explicit imports below make the providers available for direct use
and ensure they are importable.
"""

from app.providers.openrouter import provider as openrouter_provider  # noqa: F401
from app.providers.groq import provider as groq_provider  # noqa: F401
from app.providers.google_ai import provider as google_ai_provider  # noqa: F401
from app.providers.cloudflare import provider as cloudflare_provider  # noqa: F401
from app.providers.github_models import provider as github_models_provider  # noqa: F401
from app.providers.hyperbolic import provider as hyperbolic_provider  # noqa: F401
from app.providers.sambanova import provider as sambanova_provider  # noqa: F401
from app.providers.scaleway import provider as scaleway_provider  # noqa: F401
from app.providers.cohere import provider as cohere_provider  # noqa: F401
from app.providers.kluster import provider as kluster_provider  # noqa: F401
from app.providers.ovh import provider as ovh_provider  # noqa: F401
from app.providers.chutes import provider as chutes_provider  # noqa: F401
from app.providers.lambda_labs import provider as lambda_labs_provider  # noqa: F401

ALL_PROVIDERS = [
    openrouter_provider,
    groq_provider,
    google_ai_provider,
    cloudflare_provider,
    github_models_provider,
    hyperbolic_provider,
    sambanova_provider,
    scaleway_provider,
    cohere_provider,
    kluster_provider,
    ovh_provider,
    chutes_provider,
    lambda_labs_provider,
]
