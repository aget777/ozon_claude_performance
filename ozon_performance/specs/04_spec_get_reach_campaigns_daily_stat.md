# Spec for get_reach_campaigns_daily_stat

## Summary

Новая публичная функция в `ozon_performance.py`, возвращающая статистику
рекламных кампаний с охватом в разбивке по дням.

`reach` — кумулятивная метрика (уникальные пользователи с начала периода).
Нельзя получить за отдельный день: API возвращает только накопленное значение
от `global_start_date` до дня D. Поэтому для каждого дня D делается
отдельный запрос за период `[global_start_date, D]`.

Остальные метрики (`views`, `clicks`, `money_spent`) в том же запросе —
тоже кумулятивные за `[global_start_date, D]`.

## Functional Requirements

### 1. Сигнатура функции

```python
def get_reach_campaigns_daily_stat(
    global_start_date: str,
    date_from: str,
    date_to: str,
) -> pd.DataFrame:
```

Параметры:
- `global_start_date` — начало накопительного периода, `YYYY-MM-DD`
- `date_from` — первый день запрашиваемого диапазона, `YYYY-MM-DD`
- `date_to`   — последний день запрашиваемого диапазона, `YYYY-MM-DD`

Precondition: `global_start_date <= date_from <= date_to`.

### 2. Алгоритм

- Получить список кампаний через `_fetch_all_campaigns()`
- Разбить campaign_id на батчи по `BATCH_SIZE = 10`
- Для каждого дня D в `[date_from, date_to]`:
  - Для каждого батча:
    - `POST /api/client/statistics` с телом:
      ```json
      {
        "campaigns": [<campaign_ids>],
        "dateFrom": "<global_start_date>",
        "dateTo":   "<D>",
        "groupBy":  "NO_GROUP_BY"
      }
      ```
    - Poll UUID → Download ZIP → Парсинг строки `Всего` из CSV
    - Каждая запись: `date=D`, `campaign_id` из имени файла,
      `views`, `clicks`, `reach`, `money_spent` из строки `Всего`

### 3. Структура CSV для groupBy=NO_GROUP_BY (открытый вопрос)

Предполагаем аналогичную структуру с `groupBy=DATE`, но без строк по дням:
```
;Рекламная кампания № ..., период global_start_date-D
;Показы;Клики;CTR (%);Охват;Ср. стоимость 1000 показов, ₽;Расход, ₽, с НДС
Всего;;1500;70;4,67;500;28,33;2250,00
```

Точная структура — **open question**, проверяется реальным запросом.

### 4. Маппинг полей CSV → DataFrame

| Колонка DataFrame | Источник |
|---|---|
| date | параметр `D` при submit |
| campaign_id | имя файла `{campaign_id}_...csv` |
| views | CSV колонка `Показы` (строка `Всего`) |
| clicks | CSV колонка `Клики` (строка `Всего`) |
| reach | CSV колонка `Охват` (строка `Всего`) |
| money_spent | CSV колонка `Расход, ₽, с НДС` (строка `Всего`) |

### 5. Возвращаемый DataFrame

| Колонка | Тип | Описание |
|---------|-----|----------|
| date | str | День D, `YYYY-MM-DD` |
| campaign_id | str | ID кампании |
| views | float | Кумулятивные показы за `[global_start_date, D]` |
| clicks | float | Кумулятивные клики за `[global_start_date, D]` |
| reach | float | Кумулятивный охват за `[global_start_date, D]` |
| money_spent | float | Кумулятивный расход за `[global_start_date, D]`, руб. |

### 6. Изменения в `ozon_performance.py`

- Константа `REACH_CAMPAIGNS_STAT_COLUMNS` уже объявлена в scaffold — не трогать
- Новая функция `_parse_zip_reach_stat(zip_bytes, day)` — парсит строку `Всего`
  (аналогично `_parse_zip_campaigns_stat`, но добавляет поле `reach`)
- Новый метод `_fetch_reach_campaigns_stat_for_period(global_start_date, date_from, date_to)`
  — цикл: для каждого D submit с `dateFrom=global_start_date`, `dateTo=D`, `groupBy=NO_GROUP_BY`
- Заменить стаб `get_reach_campaigns_daily_stat()` на полную реализацию
- Обновить docstring модуля

## Ограничения API

| Ограничение | Значение | Реализация |
|-------------|----------|------------|
| Кампаний в одном запросе | макс **10** | `BATCH_SIZE = 10` |
| Одновременных задач | макс **10** | `MAX_CONCURRENT`, `_active_uuids` |
| Период `[global_start_date, date_to]` | макс **92 дня** | precondition |
| Скачиваний в сутки | макс **1000** | мониторится оператором |

**Внимание по стоимости:** N_days × N_batches запросов (каждый день = отдельный запрос).
Для 30 дней × 9 батчей = 270 запросов на скачивание за один вызов функции.

## Possible Edge Cases

- `date_from < global_start_date` — документировать как precondition, не валидировать в коде
- Нет данных за период — возвращается пустой DataFrame с правильными колонками
- CSV-структура для `NO_GROUP_BY` отличается от `DATE` — проверить реальным запросом
- `reach = 0` — строка **пропускается** (фильтр `reach > 0`)

## Acceptance Criteria

- [ ] `get_reach_campaigns_daily_stat("2024-04-20", "2026-04-24", "2026-04-25")`
      возвращает DataFrame с колонками `["date", "campaign_id", "views", "clicks", "reach", "money_spent"]`
- [ ] Одна строка на кампанию × день (только кампании с `reach > 0`)
- [ ] `reach > 0` для всех строк
- [ ] При отсутствии данных — пустой DataFrame с правильными колонками
- [ ] Предыдущие функции работают без изменений

## Open Questions

- Точная CSV-структура для `groupBy=NO_GROUP_BY`: те же колонки что и для `DATE`
  или другой набор? Проверить реальным запросом.
- Колонка `Охват` присутствует в CSV при `NO_GROUP_BY`? Предполагаем да.
- Нужна ли фильтрация строк с `reach=0`? - да, оставляем строки, в которых reach>0
