# Реестр реализованных функций — Ozon Performance

Файл: `ozon_performance.py` → класс `OzonPerformanceClient` + публичные функции.

Обновляется после каждой реализации или изменения функции.

---

## Функция: `get_campaigns_dict`

- **Статус:** реализована
- **Дата реализации:** 2026-04-01
- **Тип:** справочник
- **Файл:** `ozon_performance.py` → `get_campaigns_dict()`
- **Spec:** `specs/01_spec_get_campaigns_dict.md`

### API-метод

- **Endpoint:** `GET /api/client/campaign`
- **Тип:** sync
- **Формат ответа:** `application/json`
- **Ссылка на сводку:** см. `info/00_api_methods.md` → раздел 3

### Параметры функции

```python
def get_campaigns_dict() -> pd.DataFrame:
```

### Поля выходного DataFrame

| Колонка | Тип pandas | Источник (поле API) | Описание |
|---------|-----------|---------------------|----------|
| `campaign_id` | object | `list[].id` (integer) | ID кампании |
| `campaign_name` | object | `list[].title` (string) | Название кампании |

### Специфика / сложности

- Ответ может прийти как `dict` с ключом `"list"` или как `list` напрямую — оба варианта обрабатываются
- Строки с `campaign_id = None` дропаются; дубликаты по `campaign_id` дедуплицируются

### История изменений

| Дата | Изменение | Причина |
|------|-----------|---------|
| 2026-04-01 | Первичная реализация | — |

---

## Функция: `get_campaigns_daily_stat`

- **Статус:** реализована
- **Дата реализации:** 2026-04-01
- **Тип:** статистика
- **Файл:** `ozon_performance.py` → `get_campaigns_daily_stat()`
- **Spec:** `specs/02_spec_get_campaigns_daily_stat.md`

### API-метод

- **Endpoint:** `POST /api/client/statistics` → `GET /api/client/statistics/{UUID}` → `GET /api/client/statistics/report`
- **Тип:** async (submit → poll → download)
- **groupBy:** `"DATE"`
- **Формат ответа:** `application/zip` → CSV внутри
- **Ссылка на сводку:** см. `info/00_api_methods.md` → раздел 2

### Параметры функции

```python
def get_campaigns_daily_stat(
    date_from: str,   # YYYY-MM-DD
    date_to: str,     # YYYY-MM-DD
) -> pd.DataFrame:
```

### Поля выходного DataFrame

| Колонка | Тип pandas | Источник (поле CSV) | Описание |
|---------|-----------|---------------------|----------|
| `date` | object | параметр `day` при submit (YYYY-MM-DD) | Дата |
| `campaign_id` | object | имя файла `{campaign_id}_*.csv` | ID кампании |
| `views` | float64 | `Показы` (строка `Всего`) | Показы за день |
| `clicks` | float64 | `Клики` (строка `Всего`) | Клики за день |
| `money_spent` | float64 | `Расход, ₽, с НДС` (строка `Всего`) | Расход за день, руб. |

### Специфика / сложности

- **1 запрос на (день × батч):** цикл по дням × батчам кампаний (max 10 кампаний/запрос)
- **Парсинг:** строка 0 — метаданные (пропуск), строка 1 — заголовки, последняя строка `Всего` — итог
- **Кодировка CSV:** UTF-8 BOM (`utf-8-sig`), разделитель `;`
- **Фильтр:** строки с `views=0` И `clicks=0` пропускаются
- **Числа:** decimal-разделитель `,` → конвертируется через `_parse_num()`

### История изменений

| Дата | Изменение | Причина |
|------|-----------|---------|
| 2026-04-01 | Первичная реализация | — |

---

## Функция: `get_ads_daily_stat`

- **Статус:** реализована
- **Дата реализации:** 2026-04-01
- **Тип:** статистика
- **Файл:** `ozon_performance.py` → `get_ads_daily_stat()`
- **Spec:** `specs/03_spec_get_ads_daily_stat.md`

### API-метод

- **Endpoint:** `POST /api/client/statistics` → `GET /api/client/statistics/{UUID}` → `GET /api/client/statistics/report`
- **Тип:** async (submit → poll → download)
- **groupBy:** `"DATE"`
- **Формат ответа:** `application/zip` → CSV внутри
- **Ссылка на сводку:** см. `info/00_api_methods.md` → раздел 2

### Параметры функции

```python
def get_ads_daily_stat(
    date_from: str,   # YYYY-MM-DD
    date_to: str,     # YYYY-MM-DD
) -> pd.DataFrame:
```

### Поля выходного DataFrame

| Колонка | Тип pandas | Источник (поле CSV) | Описание |
|---------|-----------|---------------------|----------|
| `date` | object | параметр `day` при submit (YYYY-MM-DD) | Дата |
| `campaign_id` | object | имя файла `{campaign_id}_*.csv` | ID кампании |
| `ad_id` | object | `ID баннера` | ID объявления |
| `ad_name` | object | `Название` | Название объявления |
| `views` | float64 | `Показы` (строка данных баннера) | Показы за день |
| `clicks` | float64 | `Клики` (строка данных баннера) | Клики за день |
| `money_spent` | float64 | `Расход, ₽, с НДС` (строка данных баннера) | Расход за день, руб. |

### Специфика / сложности

- **Отличие от `get_campaigns_daily_stat`:** читаются строки 2..N-1 (данные баннеров), а не строка `Всего`
- Строка `Всего` (последняя) пропускается
- **Фильтр:** строки с `views=0` И `clicks=0` пропускаются
- Тот же формат ZIP/CSV, та же кодировка и разделитель

### История изменений

| Дата | Изменение | Причина |
|------|-----------|---------|
| 2026-04-01 | Первичная реализация | — |

---

## Функция: `get_reach_campaigns_daily_stat`

- **Статус:** реализована
- **Дата реализации:** 2026-04-01
- **Тип:** охват (кумулятивная статистика)
- **Файл:** `ozon_performance.py` → `get_reach_campaigns_daily_stat()`
- **Spec:** `specs/04_spec_get_reach_campaigns_daily_stat.md`

### API-метод

- **Endpoint:** `POST /api/client/statistics` → `GET /api/client/statistics/{UUID}` → `GET /api/client/statistics/report`
- **Тип:** async (submit → poll → download)
- **groupBy:** `"NO_GROUP_BY"` — агрегат за весь переданный период (не по дням)
- **Формат ответа:** `application/zip` → CSV внутри
- **Ссылка на сводку:** см. `info/00_api_methods.md` → раздел 2

### Параметры функции

```python
def get_reach_campaigns_daily_stat(
    global_start_date: str,  # YYYY-MM-DD, начало накопительного периода
    date_from: str,          # YYYY-MM-DD, первый день запрашиваемого диапазона
    date_to: str,            # YYYY-MM-DD, последний день запрашиваемого диапазона
) -> pd.DataFrame:
```

Precondition: `global_start_date <= date_from <= date_to`.

### Поля выходного DataFrame

| Колонка | Тип pandas | Источник (поле CSV) | Описание |
|---------|-----------|---------------------|----------|
| `date` | object | параметр `day` (D) при submit | День D |
| `campaign_id` | object | имя файла `{campaign_id}_*.csv` | ID кампании |
| `views` | float64 | `Показы` (строка `Всего`) | Кумулятивные показы за `[global_start_date, D]` |
| `clicks` | float64 | `Клики` (строка `Всего`) | Кумулятивные клики за `[global_start_date, D]` |
| `reach` | float64 | `Охват` (строка `Всего`) | Кумулятивный охват за `[global_start_date, D]` |
| `money_spent` | float64 | `Расход, ₽, с НДС` (строка `Всего`) | Кумулятивный расход за `[global_start_date, D]`, руб. |

### Специфика / сложности

- **Кумулятивная логика:** `reach` — уникальные пользователи с начала периода. Нельзя получить за отдельный день. Для каждого дня D запрашивается период `[global_start_date, D]` с `groupBy=NO_GROUP_BY` → N_days × N_batches запросов
- **`REACH_MIN_SUBMIT_INTERVAL_SEC = 20`:** пауза после скачивания каждого батча — API освобождает слот NO_GROUP_BY не мгновенно. Без паузы следующий submit падает с ошибкой
- **Фильтр:** строки с `reach=0` (или `reach=None`) пропускаются
- **Стоимость:** 30 дней × 9 батчей = 270 запросов на скачивание за один вызов

### История изменений

| Дата | Изменение | Причина |
|------|-----------|---------|
| 2026-04-01 | Первичная реализация | — |

---

---

## Функция: `get_reach_ads_daily_stat`

- **Статус:** реализована
- **Дата реализации:** 2026-05-07
- **Тип:** охват (кумулятивная статистика по объявлениям)
- **Файл:** `ozon_performance.py` → `get_reach_ads_daily_stat()`
- **Spec:** `specs/05_spec_get_reach_ads_daily_stat.md`
- **Plan:** `plans/05_plan_get_reach_ads_daily_stat.md`
- **Smoke-test:** `smoke_tests/test_get_reach_ads_daily_stat.py`

### API-метод

- **Endpoint:** `POST /api/client/statistics` → `GET /api/client/statistics/{UUID}` → `GET /api/client/statistics/report`
- **Тип:** async (submit → poll → download)
- **groupBy:** `"AD"` — данные в разбивке по объявлениям за весь переданный период
- **Формат ответа:** `application/zip` → CSV внутри
- **Ссылка на сводку:** см. `info/00_api_methods.md` → раздел 2

### Параметры функции

```python
def get_reach_ads_daily_stat(
    global_start_date: str,  # YYYY-MM-DD, начало накопительного периода
    date_from: str,          # YYYY-MM-DD, первый день запрашиваемого диапазона
    date_to: str,            # YYYY-MM-DD, последний день запрашиваемого диапазона
) -> pd.DataFrame:
```

Precondition: `global_start_date <= date_from <= date_to`.

### Поля выходного DataFrame

| Колонка | Тип pandas | Источник (поле CSV) | Описание |
|---------|-----------|---------------------|----------|
| `date` | object | параметр `day` (D) при submit | День D |
| `campaign_id` | object | имя файла `{campaign_id}_*.csv` | ID кампании |
| `ad_id` | object | `ID баннера` | ID объявления |
| `ad_name` | object | `Название` | Название объявления |
| `views` | float64 | `Показы` (строка объявления) | Кумулятивные показы за `[global_start_date, D]` |
| `clicks` | float64 | `Клики` (строка объявления) | Кумулятивные клики за `[global_start_date, D]` |
| `reach` | float64 | `Охват` (строка объявления) | Кумулятивный охват за `[global_start_date, D]` |
| `money_spent` | float64 | `Расход, ₽, с НДС` (строка объявления) | Кумулятивный расход за `[global_start_date, D]`, руб. |

### Специфика / сложности

- **Кумулятивная логика:** для каждого дня D запрашивается `[global_start_date, D]` с `groupBy=AD` → N_days × N_batches запросов
- **`REACH_MIN_SUBMIT_INTERVAL_SEC = 20`:** пауза после скачивания каждого батча — подтверждено необходимой на `groupBy=AD` (аналогично `NO_GROUP_BY`)
- **Колонка `Охват` в строках объявлений при `groupBy=AD` присутствует** (подтверждено smoke-тестом)
- **Строки 2..N-1** (объявления), строка `Всего` пропускается
- **Фильтр:** строки с `reach=0` (или `reach=None`) пропускаются
- Скорость: ~32 сек/батч → 2 дня × 9 батчей ≈ 9.5 мин

### История изменений

| Дата | Изменение | Причина |
|------|-----------|---------|
| 2026-05-07 | Первичная реализация | — |

---

## Не реализованы (стабы)

| Функция | Spec |
|---------|------|
| `get_video_ads_daily_stat` | `specs/06_spec_get_video_ads_daily_stat.md` (не создан) |
