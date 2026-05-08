# Plan: get_reach_ads_daily_stat

## Контекст

На основании спецификации `specs/05_spec_get_reach_ads_daily_stat.md`.

Функция аналогична `get_reach_campaigns_daily_stat` — тот же кумулятивный
паттерн (для каждого дня D запрос `[global_start_date, D]`), но `groupBy=AD`
и парсинг строк объявлений вместо строки `Всего`.

## Изменения в `ozon_performance.py`

### 1. Новые константы
- Нет — `REACH_ADS_STAT_COLUMNS` уже объявлена в scaffold

### 2. Новые приватные функции

**`_parse_zip_reach_ads_stat(zip_bytes: bytes, day: str) -> list[dict]`**
- Аналог `_parse_zip_ads_stat`, но:
  - Читает колонку `Охват` → поле `reach`
  - Фильтр: `reach > 0` (вместо `views or clicks > 0`)
  - Строки 2..N-1 (данные объявлений), строка `Всего` пропускается

**`_fetch_reach_ads_stat_for_period(global_start_date, date_from, date_to) -> list[dict]`**
- Аналог `_fetch_reach_campaigns_stat_for_period`, но:
  - `groupBy="AD"` вместо `"NO_GROUP_BY"`
  - Парсинг через `_parse_zip_reach_ads_stat`
  - Пауза `REACH_MIN_SUBMIT_INTERVAL_SEC` после каждого батча — **оставляем**, поведение на `groupBy=AD` неизвестно; уберём после проверки если не нужна

### 3. Публичная функция

**`get_reach_ads_daily_stat(global_start_date, date_from, date_to) -> pd.DataFrame`**
- Создаёт `OzonPerformanceClient()`
- Вызывает `_fetch_reach_ads_stat_for_period(...)`
- При пустом результате возвращает `pd.DataFrame(columns=REACH_ADS_STAT_COLUMNS)`
- Возвращает `pd.DataFrame(rows).reindex(columns=REACH_ADS_STAT_COLUMNS).reset_index(drop=True)`

### 4. Изменения в существующем коде

- Docstring модуля: раскомментировать/обновить строку `get_reach_ads_daily_stat`
- Стаб `get_reach_ads_daily_stat` → заменить на полную реализацию

## Порядок реализации

1. Добавить `_parse_zip_reach_ads_stat()` рядом с `_parse_zip_ads_stat`
2. Добавить `_fetch_reach_ads_stat_for_period()` рядом с `_fetch_reach_campaigns_stat_for_period`
3. Заменить стаб `get_reach_ads_daily_stat()` на полную реализацию
4. Обновить docstring модуля
5. Создать smoke-test `smoke_tests/test_get_reach_ads_daily_stat.py`
6. Запустить smoke-test → ответить на open questions из спеки:
   - Есть ли `Охват` в строках объявлений при `groupBy=AD`
   - Нужна ли пауза `REACH_MIN_SUBMIT_INTERVAL_SEC` для `groupBy=AD`
7. При необходимости скорректировать код по результатам теста

## Проверка

- [ ] Возвращает DataFrame с колонками `["date", "campaign_id", "ad_id", "ad_name", "views", "clicks", "reach", "money_spent"]`
- [ ] `reach > 0` для всех строк
- [ ] При пустом ответе — пустой DataFrame с правильными колонками
- [ ] Существующие функции работают без изменений
