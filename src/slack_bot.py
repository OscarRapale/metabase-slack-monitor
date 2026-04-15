"""
Slack bot module.

Sets up the Bolt app, handles the /check-data slash command,
and provides a method to post data-missing alerts to Slack.
"""

import logging
from datetime import date, datetime, timedelta

from slack_bolt import App

from src.config import AppConfig
from src.metabase_client import MetabaseClient

logger = logging.getLogger(__name__)


def build_alert_blocks(result: dict, validation_time: datetime) -> list[dict]:
    """
    Build Slack Block Kit message blocks for a data-missing alert.

    Requirements:
    - Clearly indicate the affected sales date
    - Show the time validation was performed
    - Include relevant diagnostic info (e.g., row count)
    """
    sales_date = result["checked_date"]
    row_count = result["row_count"]

    blocks = [
        {
            "type": "header",
            "text": {
                "type": "plain_text",
                "text": "🚨 Sales Data Upload Alert",
                "emoji": True,
            },
        },
        {
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": (
                    f"The daily sales data for *{sales_date}* appears to be "
                    f"*missing or incomplete*.\n\n"
                    f"The 6:00 AM ingestion automation may have failed. "
                    f"Please investigate and re-trigger if necessary."
                ),
            },
        },
        {"type": "divider"},
        {
            "type": "section",
            "fields": [
                {
                    "type": "mrkdwn",
                    "text": f"*Affected Sales Date:*\n{sales_date}",
                },
                {
                    "type": "mrkdwn",
                    "text": f"*Validation Time:*\n{validation_time.strftime('%Y-%m-%d %H:%M:%S %Z')}",
                },
                {
                    "type": "mrkdwn",
                    "text": f"*Records Found:*\n{row_count}",
                },
                {
                    "type": "mrkdwn",
                    "text": f"*Table:*\n`{result['table']}`",
                },
            ],
        },
        {"type": "divider"},
        {
            "type": "context",
            "elements": [
                {
                    "type": "mrkdwn",
                    "text": (
                        "💡 *Next steps:* Check the ingestion logs, verify the "
                        "source data, and re-run the automation if needed."
                    ),
                },
            ],
        },
    ]

    return blocks


def build_success_blocks(result: dict, validation_time: datetime) -> list[dict]:
    """
    Build Slack Block Kit message blocks for a successful check.
    Used only for on-demand /check-data responses (not posted on schedule).
    """
    return [
        {
            "type": "header",
            "text": {
                "type": "plain_text",
                "text": "✅ Sales Data Upload Verified",
                "emoji": True,
            },
        },
        {
            "type": "section",
            "fields": [
                {
                    "type": "mrkdwn",
                    "text": f"*Sales Date:*\n{result['checked_date']}",
                },
                {
                    "type": "mrkdwn",
                    "text": f"*Checked At:*\n{validation_time.strftime('%Y-%m-%d %H:%M:%S %Z')}",
                },
                {
                    "type": "mrkdwn",
                    "text": f"*Records Found:*\n{result['row_count']}",
                },
                {
                    "type": "mrkdwn",
                    "text": f"*Table:*\n`{result['table']}`",
                },
            ],
        },
    ]


def create_slack_app(config: AppConfig, metabase_client: MetabaseClient) -> App:
    """
    Create and configure the Slack Bolt app with all handlers.

    Args:
        config: Full application config.
        metabase_client: Initialized MetabaseClient instance.

    Returns:
        A configured Bolt App ready to be started.
    """
    app = App(token=config.slack.bot_token)

    @app.command("/check-data")
    def handle_check_data(ack, respond, command):
        """
        Handle the /check-data slash command.

        Usage:
            /check-data              → checks yesterday's data (default)
            /check-data 2026-03-08   → checks a specific date
        """
        ack()  # Acknowledge within 3 seconds (Slack requirement)

        # Parse optional date argument
        text = command.get("text", "").strip()
        if text:
            try:
                target_date = date.fromisoformat(text)
            except ValueError:
                respond(
                    text=f"❌ Invalid date format: `{text}`. Use YYYY-MM-DD (e.g., `2026-03-08`).",
                )
                return
        else:
            # Default: check yesterday's data
            target_date = date.today() - timedelta(days=1)

        respond(text=f"🔍 Checking sales data for *{target_date.isoformat()}*...")

        try:
            validation_time = datetime.now()
            result = metabase_client.check_data_uploaded(target_date=target_date)

            if result["has_data"]:
                blocks = build_success_blocks(result, validation_time)
            else:
                blocks = build_alert_blocks(result, validation_time)

            respond(blocks=blocks, text=f"Data check for {target_date}")

        except Exception as e:
            logger.exception("Error during on-demand data check")
            respond(
                text=(
                    f"❌ Error checking data: `{str(e)}`\n"
                    f"Check the bot logs for details."
                ),
            )

    return app


def post_scheduled_alert(
    app: App,
    config: AppConfig,
    metabase_client: MetabaseClient,
) -> None:
    """
    Run the scheduled daily validation and post to Slack if data is missing.

    This is called by the scheduler module. Per requirements:
    - Checks YESTERDAY's sales data (the 6 AM automation pulls previous day)
    - Only posts to Slack if data is MISSING (silent on success)
    - Includes affected date, validation timestamp, and diagnostic info
    """
    yesterday = date.today() - timedelta(days=1)
    validation_time = datetime.now()

    logger.info(f"Running scheduled data check for {yesterday.isoformat()}")

    try:
        result = metabase_client.check_data_uploaded(target_date=yesterday)

        if result["has_data"]:
            # Requirement: "No alert is sent when the data upload was successful"
            logger.info(
                f"✅ Scheduled check passed: {result['row_count']} rows "
                f"found for {yesterday.isoformat()}. No alert needed."
            )
            return

        # Data is missing — send the alert
        logger.warning(
            f"⚠️  Scheduled check FAILED: No data for {yesterday.isoformat()}"
        )
        blocks = build_alert_blocks(result, validation_time)

        app.client.chat_postMessage(
            channel=config.slack.channel_id,
            blocks=blocks,
            text=f"🚨 Sales data missing for {yesterday.isoformat()}",
        )
        logger.info("Alert posted to Slack successfully")

    except Exception as e:
        logger.exception("Error during scheduled data check")
        # Even if the check fails, try to notify the team
        try:
            app.client.chat_postMessage(
                channel=config.slack.channel_id,
                text=(
                    f"🚨 *Data Validation Error*\n\n"
                    f"The scheduled sales data check for *{yesterday.isoformat()}* "
                    f"failed with an error:\n```{str(e)}```\n"
                    f"Validation time: {validation_time.strftime('%Y-%m-%d %H:%M:%S')}\n"
                    f"Please check the bot logs and investigate."
                ),
            )
        except Exception as slack_err:
            logger.critical(f"Failed to send error alert to Slack: {slack_err}")
