"""Debug: скачать один отчёт и распечатать содержимое CSV."""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

import io
import zipfile
from dotenv import load_dotenv
load_dotenv(PROJECT_ROOT / ".env")

from ozon_performance import OzonPerformanceClient, CAMPAIGN_LIST_PATH, SUBMIT_PATH, POLL_PATH_PREFIX, DOWNLOAD_PATH, BASE_URL, HTTP_TIMEOUT_SEC

client = OzonPerformanceClient()

# Берём первые 3 кампании
campaigns = client._fetch_all_campaigns()
ids = [c["id"] for c in campaigns[:3]]
print(f"Кампании: {ids}")

# Submit
uuid = client._submit_report(ids, "2026-04-24", "2026-04-24", "DATE")
print(f"UUID: {uuid}")

# Poll
client._poll_uuid(uuid)
print("Отчёт готов")

# Download raw
url = f"{BASE_URL}{DOWNLOAD_PATH}"
resp = client._session.get(url, headers=client._headers(), params={"UUID": uuid}, timeout=HTTP_TIMEOUT_SEC)
print(f"Content-Type: {resp.headers.get('Content-Type')}")
print(f"Content len: {len(resp.content)}")

# Распаковать zip
with zipfile.ZipFile(io.BytesIO(resp.content)) as zf:
    print(f"Файлы в zip: {zf.namelist()}")
    for name in zf.namelist()[:2]:  # первые 2 файла
        print(f"\n--- {name} ---")
        with zf.open(name) as f:
            print(f.read().decode("utf-8", errors="replace")[:1000])
