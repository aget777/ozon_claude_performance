import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from dotenv import load_dotenv
load_dotenv(PROJECT_ROOT / ".env")

from ozon_performance import get_reach_ads_daily_stat

import os

global_start_date = os.getenv("TEST_GLOBAL_START_DATE")
date_from = os.getenv("TEST_START_DATE")
date_to = os.getenv("TEST_END_DATE")

if not all([global_start_date, date_from, date_to]):
    raise RuntimeError(
        "Задай TEST_GLOBAL_START_DATE, TEST_START_DATE, TEST_END_DATE в .env"
    )

print(f"Запрос: global_start={global_start_date}, {date_from} → {date_to}")
df = get_reach_ads_daily_stat(global_start_date, date_from, date_to)

print(f"\nShape: {df.shape}")
print(f"Columns: {list(df.columns)}")
print(f"\n{df.head(5).to_string(index=False)}")

assert list(df.columns) == ["date", "campaign_id", "ad_id", "ad_name", "views", "clicks", "reach", "money_spent"], \
    f"Неверные колонки: {list(df.columns)}"

if len(df) > 0:
    assert (df["reach"] > 0).all(), "Есть строки с reach <= 0"

print("\nOK")
