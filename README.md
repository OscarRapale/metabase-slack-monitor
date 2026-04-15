# Metabase Slack Monitor

Automated Slack notification system that validates daily sales data uploads in Metabase and alerts the team when data is missing or incomplete.

## Overview

An automation runs every day at 6:00 AM to pull the previous day's sales data into a database that Metabase reads. This monitor validates that the data actually arrived and notifies the team via Slack if it didn't.

### How It Works

```
┌─────────────┐     ┌──────────────────┐     ┌─────────────┐
│  Scheduler   │────▶│  Metabase Client  │────▶│  Metabase   │
│ (8:00 AM)    │     │  (REST API call)  │     │  (Database)  │
└──────┬───────┘     └────────┬─────────┘     └─────────────┘
       │                      │
       │              ┌───────▼────────┐
       │              │  Data found?   │
       │              └───┬────────┬───┘
       │                  │        │
       │                 YES       NO
       │                  │        │
       │           ┌──────▼──┐  ┌──▼──────────┐
       │           │ Log only │  │ Post alert  │
       │           │ (silent) │  │ to Slack    │
       │           └─────────┘  └─────────────┘
```

1. **Scheduler** fires at 8:00 AM (Monday–Friday), well after the 6:00 AM data automation and before the 8:30 AM alert deadline.
2. **Metabase Client** authenticates with the Metabase API and runs a `SELECT COUNT(*)` query against the sales table, filtered by yesterday's date.
3. **Decision**: If rows exist, the check passes silently (log only). If no rows are found, a formatted alert is posted to the designated Slack channel.
4. **On-demand checks** are also available via the `/check-data` slash command.

## Architecture

```
metabase-slack-monitor/
├── docker-compose.yml        # Local dev environment (Metabase + Postgres)
├── requirements.txt          # Python dependencies
├── .env.example              # Environment variable template
├── seed/
│   └── init.sql              # Sample data for local testing
├── src/
│   ├── __init__.py
│   ├── config.py             # Configuration loader (reads .env)
│   ├── metabase_client.py    # Metabase REST API client
│   ├── slack_bot.py          # Slack Bolt app + alert formatting
│   ├── scheduler.py          # APScheduler cron job setup
│   └── main.py               # Entry point — wires everything together
└── tests/
    ├── __init__.py
    ├── test_metabase.py       # Test Metabase connectivity + queries
    └── test_scheduled_alert.py # Simulate scheduled alert
```

### Module Responsibilities

| Module | Responsibility |
|---|---|
| `config.py` | Loads and validates all settings from environment variables. Single source of truth — no other module reads `os.environ` directly. |
| `metabase_client.py` | Authenticates with Metabase (API key or session token) and runs native SQL queries via the `/api/dataset` endpoint to check for data presence. |
| `slack_bot.py` | Creates the Bolt app, handles the `/check-data` slash command, formats Block Kit messages for alerts and success responses, and posts scheduled alerts to the channel. |
| `scheduler.py` | Configures APScheduler with a cron trigger to run the daily validation. Runs in a background thread so it doesn't block Slack event handling. |
| `main.py` | Startup sequence: loads config → verifies Metabase is reachable → creates Slack app → starts scheduler → connects via Socket Mode. |

## Setup

### Prerequisites

- Python 3.11+
- Docker and Docker Compose (for local development)
- A Slack workspace with permissions to create apps

### 1. Clone and Install Dependencies

```bash
cd metabase-slack-monitor
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Configure Environment Variables

```bash
cp .env.example .env
```

Edit `.env` with your values:

| Variable | Description | Example |
|---|---|---|
| `METABASE_URL` | Base URL of Metabase instance | `http://localhost:3000` |
| `METABASE_API_KEY` | API key from Metabase Admin | `mb_aBcDeFgHiJ...` |
| `METABASE_DATABASE_ID` | Database ID in Metabase (from Admin > Databases URL) | `2` |
| `METABASE_TABLE_NAME` | Table to monitor for daily data | `daily_uploads` |
| `METABASE_DATE_COLUMN` | Column containing the upload/sales date | `upload_date` |
| `SLACK_BOT_TOKEN` | Bot token (`xoxb-...`) from OAuth & Permissions | `xoxb-123...` |
| `SLACK_APP_TOKEN` | App-level token (`xapp-...`) for Socket Mode | `xapp-1-A0...` |
| `SLACK_CHANNEL_ID` | Channel ID where alerts are posted | `C0AKMLJ2W92` |
| `CHECK_HOUR` | Hour to run daily check (24h format) | `8` |
| `CHECK_MINUTE` | Minute to run daily check | `0` |
| `CHECK_DAYS` | Comma-separated days to run | `mon,tue,wed,thu,fri` |

### 3. Slack App Setup

1. Go to [api.slack.com/apps](https://api.slack.com/apps) → **Create New App** → **From scratch**
2. **Socket Mode**: Enable and create an app-level token with `connections:write` scope
3. **OAuth & Permissions**: Add bot scopes `chat:write` and `commands`
4. **Slash Commands**: Create `/check-data` with description "Check if sales data was uploaded"
5. **Install App** to your workspace
6. **Invite the bot** to the alert channel: `/invite @YourBotName`

### 4. Local Development Environment (Optional)

For testing without a production Metabase instance:

```bash
docker compose up -d
```

This starts Metabase at `http://localhost:3000` with a Postgres database containing sample data. See `seed/init.sql` for the test data structure.

### 5. Run the Bot

```bash
python -m src.main
```

Expected startup logs:
```
Starting Metabase Slack Monitor...
Configuration loaded
Metabase is reachable at http://localhost:3000
Slack app created
Scheduled daily check at 08:00 on mon, tue, wed, thu, fri
Connecting to Slack via Socket Mode...
```

## Usage

### Scheduled Checks (Automatic)

The bot automatically checks each weekday at the configured time (default: 8:00 AM). It validates that the previous day's sales data exists. If data is missing, an alert is posted to the configured Slack channel. If data is present, the check passes silently with only a log entry.

### On-Demand Checks (Slash Command)

| Command | Behavior |
|---|---|
| `/check-data` | Checks yesterday's data (default) |
| `/check-data 2026-03-08` | Checks a specific date |

The slash command always responds (both success and failure), unlike the scheduled check which is silent on success.

### Alert Format

When data is missing, the Slack alert includes:

- **Affected Sales Date**: The date whose data is missing
- **Validation Time**: When the check was performed
- **Records Found**: Number of rows found (0 for missing data)
- **Table**: The monitored table name
- **Next Steps**: Guidance to check ingestion logs and re-run if needed

## Validation Logic

The core check runs this SQL query against the Metabase API:

```sql
SELECT COUNT(*) AS row_count
FROM {table_name}
WHERE {date_column}::date = '{target_date}'
```

- `row_count > 0` → Data present → No alert (scheduled) or success message (on-demand)
- `row_count = 0` → Data missing → Alert posted to Slack

## Error Handling

The bot handles failures at multiple levels:

| Scenario | Behavior |
|---|---|
| Metabase unreachable at startup | Bot logs error and exits before connecting to Slack |
| Metabase API error during check | Catches exception, posts error notification to Slack with the error details |
| Slack API error when posting alert | Logs critical error (fallback if even error notification fails) |
| Invalid date in slash command | Responds with format hint (YYYY-MM-DD) |

## Testing

### Test Metabase Connectivity

```bash
python -m tests.test_metabase
```

Verifies: health check, today's data (should be missing), yesterday's data (should be present).

### Test Scheduled Alert

```bash
python -m tests.test_scheduled_alert
```

Simulates the 8:00 AM scheduled check. To test the alert posting, temporarily remove yesterday's data:

```bash
docker exec -it metabase-postgres psql -U metabase -d client_data \
  -c "DELETE FROM daily_uploads WHERE upload_date = CURRENT_DATE - INTERVAL '1 day';"
```

### Test Scenarios Covered

| Scenario | Expected Result |
|---|---|
| Previous day's data present | Silent (log only), no Slack message |
| Previous day's data missing | Alert posted to Slack channel |
| Specific date check (data present) | Success response via slash command |
| Specific date check (data missing) | Alert response via slash command |
| Metabase API failure | Error notification posted to Slack |
| Invalid date format in command | User-friendly error message |

## Deploying to Production

When moving from the local test environment to the client's production setup, only the `.env` values change:

1. Update `METABASE_URL` to the production Metabase instance URL
2. Generate a new `METABASE_API_KEY` from the production Metabase admin
3. Set `METABASE_DATABASE_ID` to the production database ID
4. Set `METABASE_TABLE_NAME` and `METABASE_DATE_COLUMN` to the actual sales table and date column
5. Create the Slack app in the client's workspace and update the Slack tokens
6. Set `SLACK_CHANNEL_ID` to the client's designated alert channel
7. Adjust `CHECK_HOUR`/`CHECK_MINUTE` if the timezone or schedule requirements differ

The Python code requires **zero changes** between environments.

## Dependencies

| Package | Purpose |
|---|---|
| `slack-bolt` | Slack app framework (event handling, slash commands) |
| `slack-sdk` | Slack API client (posting messages) |
| `requests` | HTTP client for Metabase REST API |
| `APScheduler` | Background job scheduling (cron-based) |
| `python-dotenv` | Environment variable loading from `.env` files |
