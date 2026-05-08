# CLAUDE.md — ozon_performance

## Setup

```bash
pip install -r requirements.txt
```

Credentials в `.env` (скопируй из `.env.example`):

```
CLIENT_ID=...
CLIENT_SECRET=...
```

`OzonPerformanceClient` читает из `CLIENT_ID` / `CLIENT_SECRET`, или передай явно в конструктор.

## Running

Smoke-test из REPL (нужны реальные credentials):
```python
from ozon_performance import get_campaigns_dict
df = get_campaigns_dict()
print(df.shape)
```

## Architecture

Single-file library: `ozon_performance.py`.

**`OzonPerformanceClient`** — internal HTTP client:
- OAuth 2.0 `client_credentials`; токен авто-обновляется за 60 сек до истечения
- `_fetch_all_campaigns()` → `GET /api/client/campaign` → `data["list"]`
- `_submit_report()` → `POST /api/client/statistics` → UUID (async)
- `_poll_uuid()` → `GET /api/client/statistics/{UUID}` каждые 10 сек (max 60 попыток ≈ 10 мин)
- `_download_report()` → `GET /api/client/statistics/report?UUID=...`
- 429 handling: exponential backoff, max 3 retries, starts at 5 сек

**Public functions** (all return `pd.DataFrame`):

| Функция | Тип | Статус |
|---------|-----|--------|
| `get_campaigns_dict()` | справочник | ✅ реализована |
| `get_campaigns_daily_stat(date_from, date_to)` | статистика | ⬜ не реализована |
| `get_ads_daily_stat(date_from, date_to)` | статистика | ⬜ не реализована |
| `get_reach_campaigns_daily_stat(global_start_date, date_from, date_to)` | охват | ⬜ не реализована |
| `get_reach_ads_daily_stat(global_start_date, date_from, date_to)` | охват | ✅ реализована |
| `get_video_ads_daily_stat(global_start_date, date_from, date_to)` | видео/охват | ⬜ не реализована |

**Семантика охвата (reach):**
`reach` — кумулятивная метрика (уникальные пользователи с начала периода).
Для каждого дня D запрашивается `[global_start_date, D]` с `groupBy=NO_GROUP_BY`.
Дневные приросты (`increment`) вычисляются локально через `groupby().diff()`.

**Правила запроса данных:**
- **Статистика (без охватов):** 1 запрос на (день × батч), `groupBy=DATE` или `groupBy=AD`.
- **Охват:** 1 запрос на (день × батч), `groupBy=NO_GROUP_BY`, период `[global_start_date, D]`.

**Report flow (ASYNC):**
1. Fetch all campaigns → split into batches of ≤10
2. For each (day, batch): submit → poll → download → parse rows
3. Collect all dicts → `pd.DataFrame` with fixed column order

## API Endpoints

| Endpoint | Назначение |
|----------|-----------|
| `POST /api/client/token` | OAuth token |
| `GET /api/client/campaign` | список кампаний |
| `POST /api/client/statistics` | submit отчёта → UUID |
| `GET /api/client/statistics/{UUID}` | статус отчёта (`state`: OK/ERROR/PENDING/WAIT) |
| `GET /api/client/statistics/report?UUID=...` | скачать отчёт |

## API Constraints

- Max **10 кампаний** на запрос статистики (`BATCH_SIZE = 10`)
- Max **10 одновременных** задач генерации (`MAX_CONCURRENT = 10`)
- Max **1000 скачиваний** отчётов в сутки (не enforced в коде)
- `MIN_SUBMIT_INTERVAL_SEC = 3` — пейсинг между POST submit

## Implementation Progress

Шаг 4 — реализация функций по одной:
- [x] `get_campaigns_dict` — справочник (scaffold готов)
- [x] `get_campaigns_daily_stat` — spec: `specs/02_spec_get_campaigns_daily_stat.md`
- [x] `get_ads_daily_stat` — spec: `specs/03_spec_get_ads_daily_stat.md`
- [ ] `get_reach_campaigns_daily_stat` — spec: `specs/04_spec_get_reach_campaigns_daily_stat.md`
- [x] `get_reach_ads_daily_stat` — spec: `specs/05_spec_get_reach_ads_daily_stat.md`
- [ ] `get_video_ads_daily_stat` — spec: `specs/06_spec_get_video_ads_daily_stat.md`

## Windows Encoding

`ozon_performance.py` перенастраивает `sys.stdout/stderr` на UTF-8 при импорте — обязательно на Windows.
