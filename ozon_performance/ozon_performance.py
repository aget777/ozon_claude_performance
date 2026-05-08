"""Ozon Performance API client.

Публичные функции, возвращающие pandas DataFrame:
- get_campaigns_dict()                                                 — справочник рекламных кампаний
- get_campaigns_daily_stat(date_from, date_to)                        — статистика кампаний по дням (без охватов)
- get_ads_daily_stat(date_from, date_to)                              — статистика объявлений по дням (без охватов)
- get_reach_campaigns_daily_stat(global_start_date, date_from, date_to) — охват кампаний, накопительный итог по дням
- get_reach_ads_daily_stat(global_start_date, date_from, date_to)     — охват объявлений по дням, groupBy=AD, накопительный итог
- get_video_ads_daily_stat(global_start_date, date_from, date_to)     — видео-статистика объявлений, накопительный итог по дням

Учётные данные читаются из переменных окружения CLIENT_ID и CLIENT_SECRET
(или передаются явно в OzonPerformanceClient).
"""

from __future__ import annotations

import csv
import io
import logging
import os
import time
import zipfile
from datetime import datetime, timedelta
from typing import Any, Iterable

import sys

import pandas as pd
import requests
from tqdm.auto import tqdm

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

logger = logging.getLogger(__name__)

# ── Константы ─────────────────────────────────────────────────────────────────

BASE_URL = "https://api-performance.ozon.ru"
TOKEN_PATH = "/api/client/token"
TOKEN_TTL_SEC = 3600

CAMPAIGN_LIST_PATH = "/api/client/campaign"
SUBMIT_PATH = "/api/client/statistics"
POLL_PATH_PREFIX = "/api/client/statistics/"
DOWNLOAD_PATH = "/api/client/statistics/report"

BATCH_SIZE = 10             # максимум кампаний в одном запросе статистики
MAX_CONCURRENT = 10         # максимум одновременных задач генерации отчётов
POLL_INTERVAL_SEC = 10      # пауза между проверками готовности отчёта
POLL_MAX_ATTEMPTS = 60      # макс. попыток (~600 сек = 10 мин)
MIN_SUBMIT_INTERVAL_SEC = 3 # минимум между POST submit

HTTP_TIMEOUT_SEC = 30
RATE_LIMIT_RETRY_MAX = 5
RATE_LIMIT_BASE_SEC = 5

# Для NO_GROUP_BY (reach) API разрешает только 1 активный запрос одновременно.
# Слот освобождается не сразу после скачивания — нужна пауза между батчами.
REACH_MIN_SUBMIT_INTERVAL_SEC = 20

TOKEN_REFRESH_LEEWAY_SEC = 60

# ── Колонки итоговых DataFrame ─────────────────────────────────────────────────

CAMPAIGNS_DICT_COLUMNS = [
    "campaign_id",
    "campaign_name",
]

CAMPAIGNS_STAT_COLUMNS = [
    "date",
    "campaign_id",
    "views",
    "clicks",
    "money_spent",
]

ADS_STAT_COLUMNS = [
    "date",
    "campaign_id",
    "ad_id",
    "ad_name",
    "views",
    "clicks",
    "money_spent",
]

REACH_CAMPAIGNS_STAT_COLUMNS = [
    "date",
    "campaign_id",
    "views",
    "clicks",
    "reach",
    "money_spent",
]

REACH_ADS_STAT_COLUMNS = [
    "date",
    "campaign_id",
    "ad_id",
    "ad_name",
    "views",
    "clicks",
    "reach",
    "money_spent",
]

VIDEO_ADS_STAT_COLUMNS = [
    "date",
    "views",
    "viewable_views",
    "clicks",
    "reach",
    "quartile_25",
    "quartile_50",
    "quartile_75",
    "quartile_100",
    "views_with_sound",
    "money_spent",
]


# ── Клиент ────────────────────────────────────────────────────────────────────

class OzonPerformanceClient:
    """HTTP-клиент для Ozon Performance с автоматической авторизацией.

    Авторизация — OAuth 2.0 grant_type=client_credentials.
    Токен живёт ~3600 сек; клиент сам запрашивает новый при истечении.
    """

    def __init__(
        self,
        client_id: str | None = None,
        client_secret: str | None = None,
    ) -> None:
        self._client_id = client_id or os.environ.get("CLIENT_ID")
        self._client_secret = client_secret or os.environ.get("CLIENT_SECRET")
        if not self._client_id or not self._client_secret:
            raise RuntimeError(
                "Учётные данные Ozon Performance не предоставлены. "
                "Передайте client_id/client_secret или задайте "
                "CLIENT_ID и CLIENT_SECRET."
            )
        self._token: str | None = None
        self._token_expires_at: float = 0.0
        self._session = requests.Session()

        self._active_uuids: set[str] = set()
        self._last_submit_ts: float = 0.0

    # ── Авторизация ────────────────────────────────────────────────────────────

    def _refresh_token(self) -> None:
        url = f"{BASE_URL}{TOKEN_PATH}"
        payload = {
            "client_id": self._client_id,
            "client_secret": self._client_secret,
            "grant_type": "client_credentials",
        }
        resp = self._session.post(url, json=payload, timeout=HTTP_TIMEOUT_SEC)
        resp.raise_for_status()
        data = resp.json()
        self._token = data["access_token"]
        expires_in = int(data.get("expires_in", TOKEN_TTL_SEC))
        self._token_expires_at = time.time() + expires_in

    def _ensure_token(self) -> None:
        if self._token is None or time.time() >= self._token_expires_at - TOKEN_REFRESH_LEEWAY_SEC:
            self._refresh_token()

    def _headers(self) -> dict[str, str]:
        self._ensure_token()
        return {
            "Authorization": f"Bearer {self._token}",
            "Accept": "application/json",
        }

    # ── HTTP-обёртки ──────────────────────────────────────────────────────────

    def _get(self, path: str, params: dict[str, Any] | None = None) -> Any:
        url = f"{BASE_URL}{path}"
        resp = self._session.get(
            url, headers=self._headers(), params=params, timeout=HTTP_TIMEOUT_SEC
        )
        resp.raise_for_status()
        return resp.json()

    def _post(self, path: str, body: dict[str, Any]) -> Any:
        url = f"{BASE_URL}{path}"
        headers = self._headers() | {"Content-Type": "application/json"}
        wait = RATE_LIMIT_BASE_SEC
        for attempt in range(RATE_LIMIT_RETRY_MAX + 1):
            try:
                resp = self._session.post(url, headers=headers, json=body, timeout=HTTP_TIMEOUT_SEC)
                resp.raise_for_status()
                return resp.json()
            except requests.HTTPError as exc:
                if exc.response is not None and exc.response.status_code == 429:
                    if attempt == RATE_LIMIT_RETRY_MAX:
                        raise
                    retry_after = int(exc.response.headers.get("Retry-After", wait))
                    logger.warning(
                        "429 Too Many Requests — ждём %d сек (попытка %d/%d)",
                        retry_after, attempt + 1, RATE_LIMIT_RETRY_MAX,
                    )
                    time.sleep(retry_after)
                    wait *= 2
                else:
                    raise

    # ── Получение списка кампаний ─────────────────────────────────────────────

    def _fetch_all_campaigns(self) -> list[dict[str, Any]]:
        """Загружает список всех кампаний аккаунта.

        Запрос: GET /api/client/campaign
        """
        data = self._get(CAMPAIGN_LIST_PATH)
        if isinstance(data, dict):
            return data.get("list") or []
        if isinstance(data, list):
            return data
        return []

    # ── Асинхронные отчёты ────────────────────────────────────────────────────

    def _submit_report(
        self,
        campaign_ids: list[int],
        date_from: str,
        date_to: str,
        group_by: str,
    ) -> str:
        """Отправляет запрос на формирование отчёта, возвращает UUID."""
        body = {
            "campaigns": campaign_ids,
            "dateFrom": date_from,
            "dateTo": date_to,
            "groupBy": group_by,
        }
        while len(self._active_uuids) >= MAX_CONCURRENT:
            self._wait_for_free_slot()
        elapsed = time.time() - self._last_submit_ts
        if elapsed < MIN_SUBMIT_INTERVAL_SEC:
            time.sleep(MIN_SUBMIT_INTERVAL_SEC - elapsed)
        data = self._post(SUBMIT_PATH, body)
        self._last_submit_ts = time.time()
        uuid = data.get("UUID") or data.get("uuid")
        if not uuid:
            raise RuntimeError(f"Запрос отчёта не вернул UUID: {data!r}")
        self._active_uuids.add(uuid)
        return uuid

    def _wait_for_free_slot(self) -> None:
        while self._active_uuids:
            for uuid in list(self._active_uuids):
                try:
                    data = self._get(f"{POLL_PATH_PREFIX}{uuid}")
                except requests.HTTPError:
                    self._active_uuids.discard(uuid)
                    return
                state = (data.get("state") or "").upper()
                if state in ("OK", "ERROR"):
                    self._active_uuids.discard(uuid)
                    return
            time.sleep(POLL_INTERVAL_SEC)

    def _poll_uuid(self, uuid: str) -> None:
        """Ожидает готовности отчёта по UUID. Бросает RuntimeError при ошибке/таймауте."""
        try:
            for _ in range(POLL_MAX_ATTEMPTS):
                data = self._get(f"{POLL_PATH_PREFIX}{uuid}")
                state = (data.get("state") or "").upper()
                if state == "OK":
                    return
                if state == "ERROR":
                    raise RuntimeError(f"Отчёт {uuid} завершился с ошибкой: {data!r}")
                time.sleep(POLL_INTERVAL_SEC)
            raise RuntimeError(f"Таймаут ожидания отчёта {uuid} после {POLL_MAX_ATTEMPTS} попыток")
        finally:
            self._active_uuids.discard(uuid)

    def _download_report(self, uuid: str) -> bytes:
        """Скачивает готовый отчёт по UUID, возвращает сырые байты (ZIP)."""
        url = f"{BASE_URL}{DOWNLOAD_PATH}"
        resp = self._session.get(
            url, headers=self._headers(), params={"UUID": uuid}, timeout=HTTP_TIMEOUT_SEC
        )
        resp.raise_for_status()
        return resp.content

    def _fetch_campaigns_stat_for_period(
        self, date_from: str, date_to: str
    ) -> list[dict[str, Any]]:
        """Загружает статистику кампаний за период, возвращает список строк.

        Алгоритм: для каждого (день, батч) — submit → poll → download → парсинг totals.
        Строки с нулевыми views и clicks пропускаются.
        """
        campaigns = self._fetch_all_campaigns()
        campaign_ids = [c["id"] for c in campaigns if c.get("id") is not None]
        if not campaign_ids:
            return []

        days = _date_range(date_from, date_to)
        batches = list(_chunks(campaign_ids, BATCH_SIZE))
        all_rows: list[dict[str, Any]] = []

        progress = tqdm(
            total=len(days) * len(batches),
            desc="Загрузка статистики кампаний",
            unit="запрос",
        )

        for day in days:
            for i, batch in enumerate(batches, 1):
                progress.set_postfix_str(f"{day}  батч {i}/{len(batches)}")
                try:
                    uuid = self._submit_report(batch, day, day, "DATE")
                    self._poll_uuid(uuid)
                    zip_bytes = self._download_report(uuid)
                    all_rows.extend(_parse_zip_campaigns_stat(zip_bytes, day))
                except (requests.HTTPError, RuntimeError) as exc:
                    logger.warning(
                        "Пропущен батч (день=%s, кампании=%s): %s", day, batch, exc
                    )
                finally:
                    progress.update(1)

        progress.close()
        return all_rows

    def _fetch_ads_stat_for_period(
        self, date_from: str, date_to: str
    ) -> list[dict[str, Any]]:
        """Загружает статистику баннеров за период, возвращает список строк."""
        campaigns = self._fetch_all_campaigns()
        campaign_ids = [c["id"] for c in campaigns if c.get("id") is not None]
        if not campaign_ids:
            return []

        days = _date_range(date_from, date_to)
        batches = list(_chunks(campaign_ids, BATCH_SIZE))
        all_rows: list[dict[str, Any]] = []

        progress = tqdm(
            total=len(days) * len(batches),
            desc="Загрузка статистики объявлений",
            unit="запрос",
        )

        for day in days:
            for i, batch in enumerate(batches, 1):
                progress.set_postfix_str(f"{day}  батч {i}/{len(batches)}")
                try:
                    uuid = self._submit_report(batch, day, day, "DATE")
                    self._poll_uuid(uuid)
                    zip_bytes = self._download_report(uuid)
                    all_rows.extend(_parse_zip_ads_stat(zip_bytes, day))
                except (requests.HTTPError, RuntimeError) as exc:
                    logger.warning(
                        "Пропущен батч (день=%s, кампании=%s): %s", day, batch, exc
                    )
                finally:
                    progress.update(1)

        progress.close()
        return all_rows

    def _fetch_reach_ads_stat_for_period(
        self, global_start_date: str, date_from: str, date_to: str
    ) -> list[dict[str, Any]]:
        """Загружает охватную статистику объявлений за период.

        Для каждого дня D запрашивает [global_start_date, D] с groupBy=AD.
        """
        campaigns = self._fetch_all_campaigns()
        campaign_ids = [c["id"] for c in campaigns if c.get("id") is not None]
        if not campaign_ids:
            return []

        days = _date_range(date_from, date_to)
        batches = list(_chunks(campaign_ids, BATCH_SIZE))
        all_rows: list[dict[str, Any]] = []

        progress = tqdm(
            total=len(days) * len(batches),
            desc="Загрузка охвата объявлений",
            unit="запрос",
        )

        for day in days:
            for i, batch in enumerate(batches, 1):
                progress.set_postfix_str(f"{day}  батч {i}/{len(batches)}")
                try:
                    uuid = self._submit_report(batch, global_start_date, day, "AD")
                    self._poll_uuid(uuid)
                    zip_bytes = self._download_report(uuid)
                    all_rows.extend(_parse_zip_reach_ads_stat(zip_bytes, day))
                    time.sleep(REACH_MIN_SUBMIT_INTERVAL_SEC)
                except (requests.HTTPError, RuntimeError) as exc:
                    logger.warning(
                        "Пропущен батч (день=%s, кампании=%s): %s", day, batch, exc
                    )
                finally:
                    progress.update(1)

        progress.close()
        return all_rows

    def _fetch_reach_campaigns_stat_for_period(
        self, global_start_date: str, date_from: str, date_to: str
    ) -> list[dict[str, Any]]:
        """Загружает охватную статистику кампаний за период.

        Для каждого дня D запрашивает [global_start_date, D] с groupBy=NO_GROUP_BY.
        """
        campaigns = self._fetch_all_campaigns()
        campaign_ids = [c["id"] for c in campaigns if c.get("id") is not None]
        if not campaign_ids:
            return []

        days = _date_range(date_from, date_to)
        batches = list(_chunks(campaign_ids, BATCH_SIZE))
        all_rows: list[dict[str, Any]] = []

        progress = tqdm(
            total=len(days) * len(batches),
            desc="Загрузка охвата кампаний",
            unit="запрос",
        )

        for day in days:
            for i, batch in enumerate(batches, 1):
                progress.set_postfix_str(f"{day}  батч {i}/{len(batches)}")
                try:
                    uuid = self._submit_report(batch, global_start_date, day, "NO_GROUP_BY")
                    self._poll_uuid(uuid)
                    zip_bytes = self._download_report(uuid)
                    all_rows.extend(_parse_zip_reach_stat(zip_bytes, day))
                    # Пауза после скачивания: API освобождает слот не мгновенно
                    time.sleep(REACH_MIN_SUBMIT_INTERVAL_SEC)
                except (requests.HTTPError, RuntimeError) as exc:
                    logger.warning(
                        "Пропущен батч (день=%s, кампании=%s): %s", day, batch, exc
                    )
                finally:
                    progress.update(1)

        progress.close()
        return all_rows


# ── Вспомогательные функции ───────────────────────────────────────────────────

def _parse_zip_campaigns_stat(zip_bytes: bytes, day: str) -> list[dict[str, Any]]:
    """Парсит ZIP-архив с CSV-файлами статистики кампаний.

    CSV-формат (разделитель ';', кодировка UTF-8 BOM):
      Строка 0: метаданные кампании — пропускается
      Строка 1: заголовки колонок
      Строки 2..N-1: данные по баннерам
      Последняя строка 'Всего': итоги по кампании → используем для daily total

    Campaign ID берётся из имени файла: {campaign_id}_{date}-{date}.csv
    """
    rows: list[dict[str, Any]] = []
    if not zip_bytes:
        return rows
    try:
        with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
            for name in zf.namelist():
                campaign_id = name.split("_")[0]
                with zf.open(name) as f:
                    content = f.read().decode("utf-8-sig", errors="replace")
                lines = content.splitlines()
                # минимум: строка метаданных + заголовки + строка Всего
                if len(lines) < 3:
                    continue
                headers = next(csv.reader([lines[1]], delimiter=";"))
                totals = next(csv.reader([lines[-1]], delimiter=";"))
                row = dict(zip(headers, totals))
                views = _parse_num(row.get("Показы"))
                clicks = _parse_num(row.get("Клики"))
                if not views and not clicks:
                    continue
                rows.append({
                    "date": day,
                    "campaign_id": campaign_id,
                    "views": views,
                    "clicks": clicks,
                    "money_spent": _parse_num(row.get("Расход, ₽, с НДС")),
                })
    except zipfile.BadZipFile as exc:
        logger.warning("Не удалось распаковать ZIP (день=%s): %s", day, exc)
    return rows


def _parse_zip_ads_stat(zip_bytes: bytes, day: str) -> list[dict[str, Any]]:
    """Парсит ZIP-архив с CSV-файлами, возвращает строки по отдельным баннерам.

    Пропускает строку 0 (метаданные), строку 1 (заголовки) и строку 'Всего'.
    Campaign ID берётся из имени файла: {campaign_id}_{date}-{date}.csv
    """
    rows: list[dict[str, Any]] = []
    if not zip_bytes:
        return rows
    try:
        with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
            for name in zf.namelist():
                campaign_id = name.split("_")[0]
                with zf.open(name) as f:
                    content = f.read().decode("utf-8-sig", errors="replace")
                lines = content.splitlines()
                # минимум: метаданные + заголовки + хотя бы одна строка данных + Всего
                if len(lines) < 4:
                    continue
                headers = next(csv.reader([lines[1]], delimiter=";"))
                # строки 2..-1 — данные баннеров (последняя строка = Всего)
                for line in lines[2:-1]:
                    if not line.strip():
                        continue
                    values = next(csv.reader([line], delimiter=";"))
                    row = dict(zip(headers, values))
                    views = _parse_num(row.get("Показы"))
                    clicks = _parse_num(row.get("Клики"))
                    if not views and not clicks:
                        continue
                    rows.append({
                        "date": day,
                        "campaign_id": campaign_id,
                        "ad_id": row.get("ID баннера") or None,
                        "ad_name": row.get("Название") or None,
                        "views": views,
                        "clicks": clicks,
                        "money_spent": _parse_num(row.get("Расход, ₽, с НДС")),
                    })
    except zipfile.BadZipFile as exc:
        logger.warning("Не удалось распаковать ZIP (день=%s): %s", day, exc)
    return rows


def _parse_zip_reach_ads_stat(zip_bytes: bytes, day: str) -> list[dict[str, Any]]:
    """Парсит ZIP-архив для охватной статистики объявлений (groupBy=AD).

    Читает строки 2..N-1 (данные объявлений), строку Всего пропускает.
    Фильтр: reach > 0.
    """
    rows: list[dict[str, Any]] = []
    if not zip_bytes:
        return rows
    try:
        with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
            for name in zf.namelist():
                campaign_id = name.split("_")[0]
                with zf.open(name) as f:
                    content = f.read().decode("utf-8-sig", errors="replace")
                lines = content.splitlines()
                if len(lines) < 4:
                    continue
                headers = next(csv.reader([lines[1]], delimiter=";"))
                for line in lines[2:-1]:
                    if not line.strip():
                        continue
                    values = next(csv.reader([line], delimiter=";"))
                    row = dict(zip(headers, values))
                    reach = _parse_num(row.get("Охват"))
                    if not reach or reach <= 0:
                        continue
                    rows.append({
                        "date": day,
                        "campaign_id": campaign_id,
                        "ad_id": row.get("ID баннера") or None,
                        "ad_name": row.get("Название") or None,
                        "views": _parse_num(row.get("Показы")),
                        "clicks": _parse_num(row.get("Клики")),
                        "reach": reach,
                        "money_spent": _parse_num(row.get("Расход, ₽, с НДС")),
                    })
    except zipfile.BadZipFile as exc:
        logger.warning("Не удалось распаковать ZIP (день=%s): %s", day, exc)
    return rows


def _parse_zip_reach_stat(zip_bytes: bytes, day: str) -> list[dict[str, Any]]:
    """Парсит ZIP-архив с CSV-файлами для охватной статистики.

    Аналогично _parse_zip_campaigns_stat, но добавляет поле reach из колонки 'Охват'.
    Фильтр: reach > 0.
    """
    rows: list[dict[str, Any]] = []
    if not zip_bytes:
        return rows
    try:
        with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
            for name in zf.namelist():
                campaign_id = name.split("_")[0]
                with zf.open(name) as f:
                    content = f.read().decode("utf-8-sig", errors="replace")
                lines = content.splitlines()
                if len(lines) < 3:
                    continue
                headers = next(csv.reader([lines[1]], delimiter=";"))
                totals = next(csv.reader([lines[-1]], delimiter=";"))
                row = dict(zip(headers, totals))
                reach = _parse_num(row.get("Охват"))
                if not reach or reach <= 0:
                    continue
                rows.append({
                    "date": day,
                    "campaign_id": campaign_id,
                    "views": _parse_num(row.get("Показы")),
                    "clicks": _parse_num(row.get("Клики")),
                    "reach": reach,
                    "money_spent": _parse_num(row.get("Расход, ₽, с НДС")),
                })
    except zipfile.BadZipFile as exc:
        logger.warning("Не удалось распаковать ZIP (день=%s): %s", day, exc)
    return rows


def _date_range(date_from: str, date_to: str) -> list[str]:
    start = datetime.strptime(date_from, "%Y-%m-%d").date()
    end = datetime.strptime(date_to, "%Y-%m-%d").date()
    if end < start:
        raise ValueError(f"date_to ({date_to}) раньше date_from ({date_from})")
    days = []
    cur = start
    while cur <= end:
        days.append(cur.isoformat())
        cur += timedelta(days=1)
    return days


def _chunks(seq: list, size: int) -> Iterable[list]:
    for i in range(0, len(seq), size):
        yield seq[i:i + size]


def _pick(row: dict[str, Any], *keys: str, default: Any = None) -> Any:
    for k in keys:
        if k in row and row[k] is not None:
            return row[k]
    return default


def _parse_num(value: Any) -> float | None:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    try:
        return float(str(value).replace(",", ".").replace(" ", ""))
    except (ValueError, TypeError):
        return None


# ── Публичные функции ─────────────────────────────────────────────────────────

def get_campaigns_dict() -> pd.DataFrame:
    """Справочник рекламных кампаний аккаунта.

    Возвращает DataFrame с колонками:
        campaign_id, campaign_name
    """
    client = OzonPerformanceClient()
    campaigns = client._fetch_all_campaigns()
    if not campaigns:
        return pd.DataFrame(columns=CAMPAIGNS_DICT_COLUMNS)

    df = pd.DataFrame([
        {
            "campaign_id": _pick(c, "id"),
            "campaign_name": _pick(c, "title"),
        }
        for c in campaigns
    ])
    df = df.dropna(subset=["campaign_id"]).drop_duplicates(subset=["campaign_id"])
    return df.reindex(columns=CAMPAIGNS_DICT_COLUMNS).reset_index(drop=True)


def get_campaigns_daily_stat(date_from: str, date_to: str) -> pd.DataFrame:
    """Статистика по рекламным кампаниям БЕЗ охватов в разбивке по дням.

    Параметры:
        date_from — начало периода, формат YYYY-MM-DD
        date_to   — конец периода,  формат YYYY-MM-DD

    Возвращает DataFrame с колонками:
        date, campaign_id, views, clicks, money_spent
    """
    client = OzonPerformanceClient()
    rows = client._fetch_campaigns_stat_for_period(date_from, date_to)
    if not rows:
        return pd.DataFrame(columns=CAMPAIGNS_STAT_COLUMNS)
    return pd.DataFrame(rows).reindex(columns=CAMPAIGNS_STAT_COLUMNS).reset_index(drop=True)


def get_ads_daily_stat(date_from: str, date_to: str) -> pd.DataFrame:
    """Статистика по рекламным объявлениям БЕЗ охватов в разбивке по дням.

    Параметры:
        date_from — начало периода, формат YYYY-MM-DD
        date_to   — конец периода,  формат YYYY-MM-DD

    Возвращает DataFrame с колонками:
        date, campaign_id, ad_id, ad_name, views, clicks, money_spent
    """
    client = OzonPerformanceClient()
    rows = client._fetch_ads_stat_for_period(date_from, date_to)
    if not rows:
        return pd.DataFrame(columns=ADS_STAT_COLUMNS)
    return pd.DataFrame(rows).reindex(columns=ADS_STAT_COLUMNS).reset_index(drop=True)


def get_reach_campaigns_daily_stat(
    global_start_date: str,
    date_from: str,
    date_to: str,
) -> pd.DataFrame:
    """Статистика по рекламным кампаниям c учётом охватов, накопительным итогом по дням.

    Охват (reach) — кумулятивная метрика: уникальные пользователи с начала периода.
    Для каждого дня D запрашивается период [global_start_date, D] с groupBy=NO_GROUP_BY.
    Дневные приросты вычисляются локально через groupby().diff() → колонка `increment`.

    Параметры:
        global_start_date — начало накопительного периода, YYYY-MM-DD
        date_from         — первый день запрашиваемого диапазона, YYYY-MM-DD
        date_to           — последний день запрашиваемого диапазона, YYYY-MM-DD

    Возвращает DataFrame с колонками:
        date, campaign_id, views, clicks, reach, money_spent
    """
    client = OzonPerformanceClient()
    rows = client._fetch_reach_campaigns_stat_for_period(global_start_date, date_from, date_to)
    if not rows:
        return pd.DataFrame(columns=REACH_CAMPAIGNS_STAT_COLUMNS)
    return pd.DataFrame(rows).reindex(columns=REACH_CAMPAIGNS_STAT_COLUMNS).reset_index(drop=True)


def get_reach_ads_daily_stat(
    global_start_date: str,
    date_from: str,
    date_to: str,
) -> pd.DataFrame:
    """Статистика по рекламным объявлениям c учётом охватов, накопительным итогом по дням.

    Охват (reach) — кумулятивная метрика. Алгоритм аналогичен get_reach_campaigns_daily_stat,
    но groupBy=AD — данные возвращаются в разбивке по объявлениям внутри кампании.

    Параметры:
        global_start_date — начало накопительного периода, YYYY-MM-DD
        date_from         — первый день запрашиваемого диапазона, YYYY-MM-DD
        date_to           — последний день запрашиваемого диапазона, YYYY-MM-DD

    Возвращает DataFrame с колонками:
        date, campaign_id, ad_id, ad_name, views, clicks, reach, money_spent
    """
    client = OzonPerformanceClient()
    rows = client._fetch_reach_ads_stat_for_period(global_start_date, date_from, date_to)
    if not rows:
        return pd.DataFrame(columns=REACH_ADS_STAT_COLUMNS)
    return pd.DataFrame(rows).reindex(columns=REACH_ADS_STAT_COLUMNS).reset_index(drop=True)


def get_video_ads_daily_stat(
    global_start_date: str,
    date_from: str,
    date_to: str,
) -> pd.DataFrame:
    """Видео-статистика по рекламным объявлениям, накопительным итогом по дням.

    Охват (reach) — кумулятивная метрика. Включает видео-специфичные метрики:
    досматриваемость (quartile_25/50/75/100), viewable_views, views_with_sound.

    Параметры:
        global_start_date — начало накопительного периода, YYYY-MM-DD
        date_from         — первый день запрашиваемого диапазона, YYYY-MM-DD
        date_to           — последний день запрашиваемого диапазона, YYYY-MM-DD

    Возвращает DataFrame с колонками:
        date, views, viewable_views, clicks, reach,
        quartile_25, quartile_50, quartile_75, quartile_100,
        views_with_sound, money_spent
    """
    raise NotImplementedError("Реализуется в Шаге 4 — spec: specs/06_spec_get_video_ads_daily_stat.md")
