# Plan: get_campaigns_daily_stat

## Контекст

На основании спецификации `specs/02_spec_get_campaigns_daily_stat.md`.

## Изменения в `ozon_performance.py`

### 1. Новые константы
- Нет — `CAMPAIGNS_STAT_COLUMNS` уже объявлена в scaffold

### 2. Новые приватные методы
- `OzonPerformanceClient._fetch_campaigns_stat_for_period(date_from, date_to)`
  - Получает список кампаний через `_fetch_all_campaigns()`
  - Разбивает на батчи по `BATCH_SIZE`
  - Для каждого (день, батч): submit → poll → download → парсинг `totals`
  - Пропускает строки где `views == 0` и `clicks == 0`
  - Возвращает `list[dict]` с ключами: `date`, `campaign_id`, `views`, `clicks`, `money_spent`

### 3. Изменения публичной функции
- Заменить стаб `get_campaigns_daily_stat()` (`raise NotImplementedError`) на полную реализацию:
  - Вызывает `_fetch_campaigns_stat_for_period(date_from, date_to)`
  - Собирает `pd.DataFrame`, `reindex` по `CAMPAIGNS_STAT_COLUMNS`
  - Возвращает пустой DataFrame с правильными колонками при пустом результате

### 4. Изменения в существующем коде
- Обновить docstring модуля: заменить строку `get_campaigns_daily_stat` —
  убрать заглушку, добавить реальное описание

## Порядок реализации

1. Добавить метод `_fetch_campaigns_stat_for_period()` в класс `OzonPerformanceClient`
2. Заменить стаб `get_campaigns_daily_stat()` на полную реализацию
3. Обновить docstring модуля
4. Создать `test_campaigns_daily_stat.py`, запустить, проверить структуру ответа API
   (верифицировать путь `report → totals` и имена полей `views`, `clicks`, `moneySpent`)

## Проверка

- [ ] `get_campaigns_daily_stat("2026-04-24", "2026-04-25")` возвращает DataFrame
      с колонками `["date", "campaign_id", "views", "clicks", "money_spent"]`
- [ ] Одна строка на кампанию × день (только ненулевые)
- [ ] `money_spent >= 0` для всех строк
- [ ] При отсутствии данных — пустой DataFrame с правильными колонками
- [ ] `get_campaigns_dict()` продолжает работать без изменений
