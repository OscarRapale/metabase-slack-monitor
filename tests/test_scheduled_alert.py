"""
Simulate the scheduled alert.

This triggers the same function the scheduler calls at 8:00 AM,
so you can verify the channel-wide alert without waiting.

Run from the project root:
    python -m tests.test_scheduled_alert
"""

import logging

from slack_bolt import App

from src.config import load_config
from src.metabase_client import MetabaseClient
from src.slack_bot import post_scheduled_alert

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)


def main():
    config = load_config()
    metabase = MetabaseClient(config.metabase)

    # Create a minimal Bolt app just for posting (no Socket Mode needed)
    app = App(token=config.slack.bot_token)

    print("🚀 Simulating scheduled alert...")
    print(f"   Channel: {config.slack.channel_id}")
    print(f"   This will check YESTERDAY's data and post to the channel if missing.\n")

    post_scheduled_alert(app, config, metabase)

    print("\n✅ Done! Check your Slack channel.")


if __name__ == "__main__":
    main()
