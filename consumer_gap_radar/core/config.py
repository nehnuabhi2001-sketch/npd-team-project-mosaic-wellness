from __future__ import annotations

import os
from dataclasses import dataclass

try:
    from dotenv import load_dotenv

    load_dotenv()
except Exception:
    pass


@dataclass(frozen=True)
class Settings:
    app_name: str
    app_env: str
    reddit_limit: int
    request_timeout_seconds: int
    cache_ttl_seconds: int
    history_limit: int
    anthropic_api_key: str
    anthropic_model: str
    use_anthropic_reports: bool
    reddit_user_agent: str



def _to_bool(value: str, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}



def get_settings() -> Settings:
    return Settings(
        app_name=os.getenv("APP_NAME", "Consumer Gap Radar"),
        app_env=os.getenv("APP_ENV", "development"),
        reddit_limit=max(10, min(int(os.getenv("REDDIT_LIMIT", "80")), 100)),
        request_timeout_seconds=max(5, int(os.getenv("REQUEST_TIMEOUT_SECONDS", "15"))),
        cache_ttl_seconds=max(60, int(os.getenv("CACHE_TTL_SECONDS", "900"))),
        history_limit=max(5, int(os.getenv("HISTORY_LIMIT", "20"))),
        anthropic_api_key=os.getenv("ANTHROPIC_API_KEY", "").strip(),
        anthropic_model=os.getenv("ANTHROPIC_MODEL", "claude-3-5-sonnet-latest").strip(),
        use_anthropic_reports=_to_bool(os.getenv("USE_ANTHROPIC_REPORTS", "true"), default=True),
        reddit_user_agent=os.getenv(
            "REDDIT_USER_AGENT",
            "ConsumerGapRadar/2.0 (by u/consumer-gap-radar-bot)",
        ).strip(),
    )
