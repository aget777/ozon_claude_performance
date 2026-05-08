# Spec for get_campaigns_daily_stat

## Summary

Новая публичная функция в `ozon_performance.py`, возвращающая статистику
по рекламным кампаниям без охватов в разбивке по дням.

## Functional Requirements

### 1. Сигнатура функции

```python
def get_campaigns_daily_stat(date_from: str, date_to: str) -> pd.DataFrame:
```

Параметры:
- `date_from` — начало периода, формат `YYYY-MM-DD`
- `date_to`   — конец периода,  формат `YYYY-MM-DD`

### 2. Алгоритм

**Асинхронный паттерн:**
- Получить список всех кампаний аккаунта через `_fetch_all_campaigns()`
- Разбить campaign_id на батчи по `BATCH_SIZE = 10` (ограничение API)
- Для каждого дня D в `[date_from, date_to]`:
  - Для каждого батча:
    - `POST /api/client/statistics` с телом:
      ```json
      {
        "campaigns": [<campaign_ids>],
        "dateFrom": "YYYY-MM-DD",
        "dateTo":   "YYYY-MM-DD",
        "groupBy":  "DATE"
      }
      ```
    - Poll UUID → `GET /api/client/statistics/{UUID}` до `state == "OK"`
    - Download → `GET /api/client/statistics/report?UUID=...`
    - Парсинг строк из отчёта
- Строки с нулевыми `views` и `clicks` пропускаются

### 3. Структура ответа API (download report)

Ответ — JSON-объект, где ключи — строковые `campaign_id`:
```json
{
  "12345": {
    "report": {
      "totals": {
        "views":      "1000",
        "clicks":     "50",
        "moneySpent": "1500,00"
      }
    }
  }
}
```

`groupBy=DATE` → данные за одну дату агрегированы в `totals` (не массив строк).
`moneySpent` приходит как строка с запятой — обрабатывается через `_parse_num()`.

### 4. Возвращаемый DataFrame

| Колонка | Тип | Описание |
|---------|-----|----------|
| date | str | Дата в формате `YYYY-MM-DD` |
| campaign_id | str | ID кампании (строковый ключ из ответа) |
| views | float | Показы |
| clicks | float | Клики |
| money_spent | float | Расход, руб. |

### 5. Изменения в `ozon_performance.py`

- Константа `CAMPAIGNS_STAT_COLUMNS` уже объявлена в scaffold — не трогать
- Новый приватный метод `_fetch_campaigns_stat_for_period(date_from, date_to)`
  реализует асинхронный цикл (день × батч) и возвращает `list[dict]`
- Заменить стаб `get_campaigns_daily_stat()` на полную реализацию
- Обновить docstring модуля

## Ограничения API

| Ограничение | Значение | Реализация |
|-------------|----------|------------|
| Кампаний в одном запросе | макс **10** | `BATCH_SIZE = 10`, разбивка батчами |
| Одновременных задач | макс **10** | `MAX_CONCURRENT`, `_active_uuids`, `_wait_for_free_slot()` |
| Скачиваний отчётов в сутки | макс **1000** | мониторится оператором |
| Длительность периода | макс **92 дня** | документируется как precondition |
| Burst-rate-limit | недокументирован | `MIN_SUBMIT_INTERVAL_SEC = 3` |

**Поведение при 429:**
- Экспоненциальный backoff: базовый интервал 5 сек, удваивается
- Макс. 3 повтора
- Учитывается заголовок `Retry-After` если присутствует

## Possible Edge Cases

- `moneySpent` — строка с запятой (`"1500,00"`) → `_parse_num()` заменяет `,` на `.`
- Поле `state` в poll-ответе — `"OK"` / `"ERROR"` / `"PENDING"` / `"WAIT"`
- Нет данных за период — возвращается `pd.DataFrame(columns=CAMPAIGNS_STAT_COLUMNS)`
- Батч провалился с HTTP-ошибкой — логируется warning, батч пропускается, остальные продолжают
- `date_from == date_to` — один день, один цикл, валидно

## Acceptance Criteria

- [x] `get_campaigns_daily_stat("2026-04-24", "2026-04-25")` возвращает DataFrame
      с колонками `["date", "campaign_id", "views", "clicks", "money_spent"]`
- [x] Одна строка на кампанию × день (только ненулевые) — 4 строки за 2 дня × 2 кампании
- [x] `money_spent >= 0` для всех строк
- [x] При отсутствии данных — пустой DataFrame с правильными колонками
- [x] Клиент не превышает `MAX_CONCURRENT = 10` одновременных задач
- [x] Между submit-запросами выдерживается `MIN_SUBMIT_INTERVAL_SEC = 3` сек

## Open Questions

Все вопросы закрыты реальным запросом:

- API возвращает **ZIP-архив** (`application/zip`), не JSON. Внутри — CSV-файлы
  по одному на кампанию: `{campaign_id}_{date}-{date}.csv`
- CSV-формат: разделитель `;`, кодировка UTF-8 BOM, строка 0 = метаданные,
  строка 1 = заголовки, последняя строка `Всего` = итоги кампании за период
- Колонки в CSV: `День;ID баннера;Название;Платформа;Показы;Клики;CTR (%);Охват;Ср. стоимость 1000 показов, ₽;Расход, ₽, с НДС`
- Числа с запятой как десятичным разделителем (`44195,45`) — обрабатывается через `_parse_num()`
- Для daily total берётся строка `Всего` из CSV (не `totals` из JSON)
