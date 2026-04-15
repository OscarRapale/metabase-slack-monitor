"""
Main entry point.

Wires together all modules:
1. Loads configuration from .env
2. Initializes the Metabase client
3. Creates the Slack Bolt app with slash command handlers
4. Sets up the background scheduler for daily checks
5. Starts everything via Socket Mode

Usage:
    python -m src.main
"""

import logging

from slack_bolt.adapter.socket_mode import SocketModeHandler

from src.config import load_config
from src.metabase_client import MetabaseClient
from src.scheduler import create_scheduler
from src.slack_bot import create_slack_app

# Logging setup
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


def main():
    logger.info("Starting Metabase Slack Monitor...")

    # Load config
    config = load_config()
    logger.info("Configuration loaded")

    # Initialize Metabase client
    metabase = MetabaseClient(config.metabase)

    if metabase.health_check():
        logger.info(f"Metabase is reachable at {config.metabase.url}")
    else:
        logger.error(f"Cannot reach Metabase at {config.metabase.url}")
        logger.error("Check METABASE_URL and ensure Metabase is running.")
        return

    # Create Slack app
    app = create_slack_app(config, metabase)
    logger.info("Slack app created")

    # Start scheduler
    scheduler = create_scheduler(app, config, metabase)
    scheduler.start()
    logger.info("Scheduler started")

    # Start Socket Mode
    logger.info("Connecting to Slack via Socket Mode...")
    handler = SocketModeHandler(app, config.slack.app_token)

    try:
        handler.start()
    except KeyboardInterrupt:
        logger.info("Shutting down...")
    finally:
        scheduler.shutdown(wait=False)
        logger.info("Scheduler stopped. Goodbye!")


if __name__ == "__main__":
    main()
