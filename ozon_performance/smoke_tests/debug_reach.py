"""Debug: проверить groupBy и лимит периода для reach-запроса."""

import sys
from pathlib import Path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from dotenv import load_dotenv
load_dotenv(PROJECT_ROOT / ".env")

import requests
from ozon_performance import OzonPerformanceClient, SUBMIT_PATH, BASE_URL

client = OzonPerformanceClient()
campaigns = client._fetch_all_campaigns()
ids = [c["id"] for c in campaigns[:3]]

# Тест 1: groupBy=NO_GROUP_BY, короткий период (7 дней)
body1 = {"campaigns": ids, "dateFrom": "2026-04-18", "dateTo": "2026-04-24", "groupBy": "NO_GROUP_BY"}
url = f"{BASE_URL}{SUBMIT_PATH}"
r1 = client._session.post(url, headers=client._headers() | {"Content-Type": "application/json"}, json=body1)
print(f"NO_GROUP_BY (7 дней): status={r1.status_code}, body={r1.text[:300]}")

# Тест 2: без groupBy
body2 = {"campaigns": ids, "dateFrom": "2026-04-18", "dateTo": "2026-04-24"}
r2 = client._session.post(url, headers=client._headers() | {"Content-Type": "application/json"}, json=body2)
print(f"Без groupBy (7 дней): status={r2.status_code}, body={r2.text[:300]}")

# Тест 3: groupBy=DATE, длинный период (2 года) — проверить лимит
body3 = {"campaigns": ids, "dateFrom": "2024-04-20", "dateTo": "2026-04-24", "groupBy": "DATE"}
r3 = client._session.post(url, headers=client._headers() | {"Content-Type": "application/json"}, json=body3)
print(f"DATE (2 года): status={r3.status_code}, body={r3.text[:300]}")
