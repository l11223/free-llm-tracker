"""Configuration management for the Free LLM Tracker App.

Reads settings from environment variables with sensible defaults.
"""

import os

from dotenv import load_dotenv

load_dotenv()

REFRESH_INTERVAL_HOURS: float = float(os.getenv("REFRESH_INTERVAL_HOURS", "6"))
CACHE_DIR: str = os.getenv("CACHE_DIR", "data/cache")
