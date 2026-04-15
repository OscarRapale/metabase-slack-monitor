"""
Scheduler module.

Uses APScheduler to run the daily data validation on a cron schedule.
The job calls post_scheduled_alert() which checks yesterday's data
and posts to Slack only if the data is missing.
"""

import logging

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from slack_bolt import App

from src.config import AppConfig
from src.metabase_client import MetabaseClient
from src.slack_bot import post_scheduled_alert

logger = logging.getLogger(__name__)


def create_scheduler(
    app: App,
    config: AppConfig,
    metabase_client: MetabaseClient,
) -> BackgroundScheduler:
    """
    Create and configure the background scheduler.

    The scheduler runs in a separate thread alongside the Bolt app,
    so it won't block Slack event handling.

    Args:
        app: The Slack Bolt app (used to post messages).
        config: Full application config.
        metabase_client: Initialized MetabaseClient instance.

    Returns:
        A configured (but not yet started) BackgroundScheduler.
    """
    scheduler = BackgroundScheduler()

    # Build the cron trigger from config
    # Example: hour=8, minute=0, days=["mon","tue","wed","thu","fri"]
    # This means: "Run at 8:00 AM, Monday through Friday"
    trigger = CronTrigger(
        hour=config.scheduler.hour,
        minute=config.scheduler.minute,
        day_of_week=",".join(config.scheduler.days),
    )

    scheduler.add_job(
        func=post_scheduled_alert,
        trigger=trigger,
        kwargs={
            "app": app,
            "config": config,
            "metabase_client": metabase_client,
        },
        id="daily_data_check",
        name="Daily Sales Data Validation",
        replace_existing=True,
    )

    logger.info(
        f"Scheduled daily check at {config.scheduler.hour:02d}:"
        f"{config.scheduler.minute:02d} on {', '.join(config.scheduler.days)}"
    )

    return scheduler
