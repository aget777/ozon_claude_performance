# Spec for get_reach_ads_daily_stat

## Summary

Новая публичная функция в `ozon_performance.py`, возвращающая статистику
рекламных объявлений с охватом в разбивке по дням.

`reach` — кумулятивная метрика (уникальные пользователи с начала периода).
Алгоритм аналогичен `get_reach_campaigns_daily_stat`, но `groupBy=AD` —
данные возвращаются в разбивке по объявлениям внутри кампании.
Для каждого дня D запрашивается период `[global_start_date, D]`.

## Functional Requirements

### 1. Сигнатура функции

```python
def get_reach_ads_daily_stat(
    global_start_date: str,  # YYYY-MM-DD, начало накопительного периода
    date_from: str,          # YYYY-MM-DD, первый день запрашиваемого диапазона
    date_to: str,            # YYYY-MM-DD, последний день запрашиваемого диапазона
) -> pd.DataFrame:
```

Precondition: `global_start_date <= date_from <= date_to`.

### 2. Алгоритм

- Получить список кампаний через `_fetch_all_campaigns()`
- Разбить campaign_ids на батчи по `BATCH_SIZE = 10`
- Для каждого дня D в `[date_from, date_to]`:
  - Для каждого батча:
    - `POST /api/client/statistics` с телом:
      ```json
      {
        "campaigns": [<campaign_ids>],
        "dateFrom": "<global_start_date>",
        "dateTo":   "<D>",
        "groupBy":  "AD"
      }
      ```
    - Poll UUID → Download ZIP → Парсинг строк объявлений из CSV
    - Каждая запись: `date=D`, `campaign_id` из имени файла,
      `ad_id`, `ad_name`, `views`, `clicks`, `reach`, `money_spent`
      из строк объявлений (строки 2..N-1, строка `Всего` пропускается)

### 3. Парсинг CSV для groupBy=AD

Структура CSV (аналогична `groupBy=DATE`, см. `info/00_api_methods.md`):
- Строка 0: метаданные кампании — пропускается
- Строка 1: заголовки (`Показы`, `Клики`, `Охват`, `Расход, ₽, с НДС`, `ID баннера`, `Название`)
- Строки 2..N-1: данные отдельных объявлений — **используем**
- Последняя строка `Всего`: итог по кампании — пропускается

Фильтр: строки с `reach=0` (или `reach=None`) пропускаются.

### 4. Возвращаемый DataFrame

| Колонка | Тип | Источник (поле CSV) | Описание |
|---------|-----|---------------------|----------|
| `date` | str | параметр `D` при submit | День D, YYYY-MM-DD |
| `campaign_id` | str | имя файла `{campaign_id}_*.csv` | ID кампании |
| `ad_id` | str | `ID баннера` | ID объявления |
| `ad_name` | str | `Название` | Название объявления |
| `views` | float | `Показы` | Кумулятивные показы за `[global_start_date, D]` |
| `clicks` | float | `Клики` | Кумулятивные клики за `[global_start_date, D]` |
| `reach` | float | `Охват` | Кумулятивный охват за `[global_start_date, D]` |
| `money_spent` | float | `Расход, ₽, с НДС` | Кумулятивный расход за `[global_start_date, D]`, руб. |

### 5. Изменения в `ozon_performance.py`

- Константа `REACH_ADS_STAT_COLUMNS` уже объявлена в scaffold — не трогать
- Добавить приватный метод `_fetch_reach_ads_stat_for_period(global_start_date, date_from, date_to)` — цикл аналогичен `_fetch_reach_campaigns_stat_for_period`, но `groupBy="AD"` и парсинг через новую функцию
- Добавить функцию `_parse_zip_reach_ads_stat(zip_bytes, day)` — аналог `_parse_zip_ads_stat`, но читает колонку `Охват` и фильтрует по `reach > 0`
- Заменить стаб `get_reach_ads_daily_stat()` на полную реализацию
- Обновить docstring модуля

## Ограничения API

| Ограничение | Значение | Реализация |
|-------------|----------|------------|
| Кампаний в одном запросе | макс **10** | `BATCH_SIZE = 10` |
| Одновременных задач | макс **10** | `MAX_CONCURRENT`, `_active_uuids` |
| Скачиваний в сутки | макс **1000** | мониторится оператором |
| Период `[global_start_date, date_to]` | макс **92 дня** | precondition |
| Пауза между submit (groupBy=AD) | уточнить — возможно `REACH_MIN_SUBMIT_INTERVAL_SEC = 20` | open question (см. ниже) |

**Поведение при 429:**
- Экспоненциальный backoff: базовый интервал 5 сек, удваивается
- Макс. 3 повтора
- Учитывается заголовок `Retry-After`

## Possible Edge Cases

- Колонка `Охват` может отсутствовать в строках объявлений для `groupBy=AD` — проверить реальным запросом; если отсутствует, строка пропускается
- `global_start_date > date_from` — задокументировать как precondition, не валидировать в коде
- Нет данных за период — возвращается пустой DataFrame с правильными колонками
- `reach = 0` — строка пропускается (фильтр `reach > 0`)
- CSV для `groupBy=AD` может не содержать строку `Всего` при единственном объявлении — парсер строк 2..N-1 должен это обработать корректно

## Acceptance Criteria

- [ ] `get_reach_ads_daily_stat("2024-04-20", "2026-04-24", "2026-04-25")` возвращает DataFrame с колонками `["date", "campaign_id", "ad_id", "ad_name", "views", "clicks", "reach", "money_spent"]`
- [ ] Одна строка на объявление × день (только объявления с `reach > 0`)
- [ ] `reach > 0` для всех строк
- [ ] При отсутствии данных — пустой DataFrame с правильными колонками
- [ ] Существующие функции работают без изменений

## Open Questions

- Присутствует ли колонка `Охват` в строках объявлений (2..N-1) при `groupBy=AD`? Предполагаем да — проверить реальным запросом.
- Распространяется ли ограничение `REACH_MIN_SUBMIT_INTERVAL_SEC = 20` на `groupBy=AD`? В коде комментарий относит паузу только к `NO_GROUP_BY`. Если `AD` свободен от этого ограничения — паузу можно убрать, что ускорит работу функции.
