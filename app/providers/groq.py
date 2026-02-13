"""Groq provider plugin."""

import logging
import os

import requests
from concurrent.futures import ThreadPoolExecutor

from app.models import ModelRecord
from app.name_resolver import NameResolver
from app.providers.base import BaseProvider, ProviderMeta, load_name_resolver

logger = logging.getLogger(__name__)


def _get_groq_limits_for_stt_model(model_id: str, api_key: str) -> dict | None:
    """Get rate limits for a speech-to-text model by sending a silent audio file."""
    logger.info("Getting limits for STT model %s...", model_id)
    script_dir = os.path.dirname(os.path.abspath(__file__))
    silence_path = os.path.join(script_dir, "..", "..", "src", "1-second-of-silence.mp3")
    try:
        with open(silence_path, "rb") as f:
            r = requests.post(
                "https://api.groq.com/openai/v1/audio/transcriptions",
                headers={"Authorization": f"Bearer {api_key}"},
                data={"model": model_id},
                files={"file": f},
            )
        r.raise_for_status()
        audio_seconds_per_minute = int(r.headers["x-ratelimit-limit-audio-seconds"])
        rpd = int(r.headers["x-ratelimit-limit-requests"])
        return {"audio-seconds/minute": audio_seconds_per_minute, "requests/day": rpd}
    except Exception as e:
        logger.error("Failed to get limits for model %s: %s", model_id, e)
        return {}


def _get_groq_limits_for_model(model_id: str, api_key: str) -> dict | None:
    """Get rate limits for a model by making a minimal request."""
    if "whisper" in model_id:
        return _get_groq_limits_for_stt_model(model_id, api_key)
    if "tts" in model_id:
        return None
    logger.info("Getting limits for chat model %s...", model_id)
    try:
        r = requests.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": model_id,
                "messages": [{"role": "user", "content": "Hi!"}],
                "max_tokens": 1,
                "stream": True,
            },
            stream=True,
        )
        r.raise_for_status()
        rpd = int(r.headers["x-ratelimit-limit-requests"])
        tpm = int(r.headers["x-ratelimit-limit-tokens"])
        return {"requests/day": rpd, "tokens/minute": tpm}
    except Exception as e:
        logger.error("Failed to get limits for model %s: %s", model_id, e)
        return {}


class GroqProvider(BaseProvider):
    """Fetches models and per-model rate limits from the Groq API."""

    def __init__(self, name_resolver: NameResolver | None = None):
        self._resolver = name_resolver

    def get_meta(self) -> ProviderMeta:
        return ProviderMeta(
            name="Groq",
            url="https://console.groq.com",
            description="Free models on Groq with per-model rate limits",
            category="free",
            required_env_vars=["GROQ_API_KEY"],
        )

    def fetch_models(self) -> list[ModelRecord]:
        meta = self.get_meta()
        api_key = os.environ["GROQ_API_KEY"]
        logger.info("Fetching Groq models...")
        r = requests.get(
            "https://api.groq.com/openai/v1/models",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            timeout=15,
        )
        r.raise_for_status()
        models = r.json()["data"]

        ret: list[ModelRecord] = []
        with ThreadPoolExecutor() as executor:
            futures = []
            for model in models:
                future = executor.submit(_get_groq_limits_for_model, model["id"], api_key)
                futures.append((model, future))

            for model, future in futures:
                limits = future.result()
                if limits is None:
                    continue
                name = self._resolver.resolve(model["id"]) if self._resolver else model["id"]
                ret.append(
                    ModelRecord(
                        id=model["id"],
                        name=name,
                        provider_name=meta.name,
                        provider_url=meta.url,
                        category=meta.category,
                        limits=limits,
                    )
                )
        ret.sort(key=lambda m: m.name)
        return ret


def _build_provider() -> GroqProvider:
    return GroqProvider(name_resolver=load_name_resolver())


provider = _build_provider()
