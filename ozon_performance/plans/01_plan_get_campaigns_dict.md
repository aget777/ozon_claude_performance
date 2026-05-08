# Plan: get_campaigns_dict

> **Примечание:** план оформлен постфактум — функция была реализована
> в составе scaffold-генерации до перехода workflow на единый цикл spec→plan→impl.

## Контекст

На основании спецификации `specs/01_spec_get_campaigns_dict.md`.

## Изменения в `ozon_performance.py`

### 1. Новые константы
- `CAMPAIGNS_DICT_COLUMNS = ["campaign_id", "campaign_name"]`
- `CAMPAIGN_LIST_PATH = "/api/client/campaign"`

### 2. Новые приватные методы
- `OzonPerformanceClient._fetch_all_campaigns()` — `GET /api/client/campaign`,
  разворачивает envelope `data["list"]`, возвращает `list[dict]`

### 3. Новая публичная функция
- `get_campaigns_dict() -> pd.DataFrame` — instantiates `OzonPerformanceClient`,
  вызывает `_fetch_all_campaigns()`, маппит `id`→`campaign_id`, `title`→`campaign_name`,
  дедуплицирует, возвращает `DataFrame` с фиксированным порядком колонок

### 4. Изменения в существующем коде
- Нет (функция добавлена в scaffold с нуля)

## Порядок реализации

1. Объявить константы `BASE_URL`, `TOKEN_PATH`, `CAMPAIGN_LIST_PATH`, `CAMPAIGNS_DICT_COLUMNS`
2. Реализовать класс `OzonPerformanceClient`:
   - OAuth (`_refresh_token`, `_ensure_token`, `_headers`)
   - HTTP-обёртки (`_get`, `_post`)
   - `_fetch_all_campaigns()`
3. Реализовать helper `_pick()` для выбора first-found ключа из словаря
4. Реализовать публичную функцию `get_campaigns_dict()`
5. Обновить docstring модуля
6. Проверить с реальным API через `test_campaigns_dict.py`

## Проверка

- [x] Функция возвращает DataFrame с колонками `CAMPAIGNS_DICT_COLUMNS`
- [x] При пустом ответе API возвращается пустой DataFrame с правильными колонками
- [x] Существующие функции работают без изменений (других ещё нет)
- [x] Smoke-test: 88 кампаний на тестовом аккаунте, `campaign_id` int, `campaign_name` str
