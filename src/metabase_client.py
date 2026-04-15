"""
Metabase API client.

Handles authentication and provides methods to check
whether data has been uploaded to a specific table on a given date.
"""

import logging
from datetime import date

import requests

from src.config import MetabaseConfig

logger = logging.getLogger(__name__)


class MetabaseClient:
    """Thin wrapper around the Metabase REST API."""

    def __init__(self, config: MetabaseConfig):
        self.base_url = config.url
        self.database_id = config.database_id
        self.table_name = config.table_name
        self.date_column = config.date_column

        # Build the auth headers once
        self._session = requests.Session()
        self._session.headers.update({"Content-Type": "application/json"})

        if config.api_key:
            # API key auth
            self._session.headers.update({"x-api-key": config.api_key})
            logger.info("Metabase client initialized with API key auth")
        else:
            # Session-based auth
            token = self._get_session_token(config.username, config.password)
            self._session.headers.update({"X-Metabase-Session": token})
            logger.info("Metabase client initialized with session auth")

    def _get_session_token(self, username: str, password: str) -> str:
        """Authenticate with username/password and return a session token."""
        response = requests.post(
            f"{self.base_url}/api/session",
            json={"username": username, "password": password},
        )
        response.raise_for_status()
        token = response.json()["id"]
        logger.debug("Obtained Metabase session token")
        return token

    def health_check(self) -> bool:
        """Verify that the Metabase instance is reachable and healthy."""
        try:
            response = self._session.get(f"{self.base_url}/api/health")
            return response.status_code == 200
        except requests.RequestException as e:
            logger.error(f"Metabase health check failed: {e}")
            return False

    def check_data_uploaded(self, target_date: date | None = None) -> dict:
        """
        Check if data exists in the monitored table for the given date.

        Uses Metabase's /api/dataset endpoint to run a native SQL query
        against the connected database. This avoids needing to pre-create
        a saved question (card) in the Metabase UI.

        Args:
            target_date: The date to check. Defaults to today.

        Returns:
            A dict with the check results:
            {
                "has_data": bool,
                "row_count": int,
                "checked_date": str,
                "table": str,
            }
        """
        if target_date is None:
            target_date = date.today()

        date_str = target_date.isoformat()

        query = f"""
            SELECT COUNT(*) AS row_count
            FROM {self.table_name}
            WHERE {self.date_column}::date = '{date_str}'
        """

        logger.info(
            f"Checking data for {date_str} in table '{self.table_name}' "
            f"(column: '{self.date_column}')"
        )

        payload = {
            "database": self.database_id,
            "type": "native",
            "native": {"query": query},
        }

        response = self._session.post(
            f"{self.base_url}/api/dataset",
            json=payload,
        )
        response.raise_for_status()

        data = response.json()
        rows = data.get("data", {}).get("rows", [])

        # The query returns a single row with COUNT(*)
        row_count = rows[0][0] if rows else 0

        result = {
            "has_data": row_count > 0,
            "row_count": row_count,
            "checked_date": date_str,
            "table": self.table_name,
        }

        if result["has_data"]:
            logger.info(f"✅ Found {row_count} rows for {date_str}")
        else:
            logger.warning(f"⚠️  No data found for {date_str}")

        return result
