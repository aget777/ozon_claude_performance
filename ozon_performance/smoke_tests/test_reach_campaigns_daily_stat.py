"""Smoke-test get_reach_campaigns_daily_stat()."""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from dotenv import load_dotenv
load_dotenv(PROJECT_ROOT / ".env")

import os
from ozon_performance import get_reach_campaigns_daily_stat

global_start_date = os.environ.get("TEST_GLOBAL_START_DATE", "2026-04-20")
date_from = os.environ.get("TEST_START_DATE", "2026-04-24")
date_to   = os.environ.get("TEST_END_DATE",   "2026-04-25")

df = get_reach_campaigns_daily_stat(global_start_date, date_from, date_to)

print(f"Shape: {df.shape}")
print(f"Columns: {list(df.columns)}")
print(df.head(5).to_string(index=True))
