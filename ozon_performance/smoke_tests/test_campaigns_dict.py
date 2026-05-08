"""Smoke-test get_campaigns_dict().

Запуск из корня проекта:
    cd ozon_performance
    python smoke_tests/test_campaigns_dict.py
"""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from dotenv import load_dotenv
load_dotenv(PROJECT_ROOT / ".env")  # читает CLIENT_ID / CLIENT_SECRET из .env

from ozon_performance import get_campaigns_dict

df = get_campaigns_dict()

print(f"Shape: {df.shape}")
print(f"Columns: {list(df.columns)}")
print(df.head(5).to_string(index=True))
