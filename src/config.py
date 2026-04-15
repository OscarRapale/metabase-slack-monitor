"""
Configuration module.

Loads environment variables and provides a validated config object.
All settings live here so no other module reads from os.environ directly.
"""

import os
import sys
from dataclasses import dataclass, field
from dotenv import load_dotenv

load_dotenv()


def _require_env(key: str) -> str:
    """Return an env var's value or exit with a clear error message."""
    value = os.getenv(key)
    if not value:
        print(f"ERROR: Missing required environment variable: {key}")
        print(f"       Copy .env.example to .env and fill in your values.")
        sys.exit(1)
    return value


@dataclass(frozen=True)
class MetabaseConfig:
    url: str
    api_key: str | None
    username: str | None
    password: str | None
    database_id: int
    table_name: str
    date_column: str

    def __post_init__(self):
        if not self.api_key and not (self.username and self.password):
            print("ERROR: Provide either METABASE_API_KEY or both METABASE_USERNAME and METABASE_PASSWORD")
            sys.exit(1)


@dataclass(frozen=True)
class SlackConfig:
    bot_token: str
    app_token: str
    channel_id: str


@dataclass(frozen=True)
class SchedulerConfig:
    hour: int
    minute: int
    days: list[str] = field(default_factory=lambda: ["mon", "tue", "wed", "thu", "fri"])


@dataclass(frozen=True)
class AppConfig:
    metabase: MetabaseConfig
    slack: SlackConfig
    scheduler: SchedulerConfig


def load_config() -> AppConfig:
    """Build and return the full application config from environment variables."""

    metabase = MetabaseConfig(
        url=_require_env("METABASE_URL").rstrip("/"),
        api_key=os.getenv("METABASE_API_KEY"),
        username=os.getenv("METABASE_USERNAME"),
        password=os.getenv("METABASE_PASSWORD"),
        database_id=int(_require_env("METABASE_DATABASE_ID")),
        table_name=_require_env("METABASE_TABLE_NAME"),
        date_column=_require_env("METABASE_DATE_COLUMN"),
    )

    slack = SlackConfig(
        bot_token=_require_env("SLACK_BOT_TOKEN"),
        app_token=_require_env("SLACK_APP_TOKEN"),
        channel_id=_require_env("SLACK_CHANNEL_ID"),
    )

    days_str = os.getenv("CHECK_DAYS", "mon,tue,wed,thu,fri")
    scheduler = SchedulerConfig(
        hour=int(os.getenv("CHECK_HOUR", "8")),
        minute=int(os.getenv("CHECK_MINUTE", "0")),
        days=[d.strip() for d in days_str.split(",")],
    )

    return AppConfig(metabase=metabase, slack=slack, scheduler=scheduler)
