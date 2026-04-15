"""
Quick test script for the Metabase client.

Run from the project root:
    python -m tests.test_metabase

Make sure your .env file has the Metabase values filled in.
"""

import logging
from datetime import date, timedelta

from src.config import load_config
from src.metabase_client import MetabaseClient

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)


def main():
    config = load_config()
    client = MetabaseClient(config.metabase)

    # ── Test 1: Health check ─────────────────────────────────
    print("\n🏥 Test 1: Health check")
    healthy = client.health_check()
    print(f"   Metabase is {'healthy ✅' if healthy else 'unreachable ❌'}")

    # ── Test 2: Check today (should have NO data) ────────────
    print("\n📅 Test 2: Check today's data")
    result_today = client.check_data_uploaded()
    print(f"   Date:      {result_today['checked_date']}")
    print(f"   Has data:  {result_today['has_data']}")
    print(f"   Row count: {result_today['row_count']}")

    # ── Test 3: Check yesterday (should HAVE data) ───────────
    print("\n📅 Test 3: Check yesterday's data")
    yesterday = date.today() - timedelta(days=1)
    result_yesterday = client.check_data_uploaded(target_date=yesterday)
    print(f"   Date:      {result_yesterday['checked_date']}")
    print(f"   Has data:  {result_yesterday['has_data']}")
    print(f"   Row count: {result_yesterday['row_count']}")

    # ── Summary ──────────────────────────────────────────────
    print("\n" + "=" * 50)
    if not result_today["has_data"] and result_yesterday["has_data"]:
        print("🎉 Everything works as expected!")
        print("   → Today has no data (bot would alert)")
        print("   → Yesterday has data (bot would stay quiet)")
    else:
        print("🤔 Unexpected results — double-check your .env values")
        print("   METABASE_DATABASE_ID, METABASE_TABLE_NAME, METABASE_DATE_COLUMN")


if __name__ == "__main__":
    main()
