# Plan: get_reach_campaigns_daily_stat

## Контекст

На основании спецификации `specs/04_spec_get_reach_campaigns_daily_stat.md`.

## Изменения в `ozon_performance.py`

### 1. Новые константы
- Нет — `REACH_CAMPAIGNS_STAT_COLUMNS` уже объявлена в scaffold

### 2. Новые модуль-уровневые функции
- `_parse_zip_reach_stat(zip_bytes, day)` — парсит строку `Всего` из ZIP/CSV,
  аналогично `_parse_zip_campaigns_stat`, но:
  - добавляет поле `reach` из CSV колонки `Охват`
  - фильтр: `reach > 0` (пропускает строки с нулевым охватом)

### 3. Новые приватные методы клиента
- `OzonPerformanceClient._fetch_reach_campaigns_stat_for_period(global_start_date, date_from, date_to)`
  — для каждого дня D submit с `dateFrom=global_start_date`, `dateTo=D`, `groupBy=NO_GROUP_BY`
  — остальная оркестрация (батчи, poll, download) — аналогична предыдущим методам

### 4. Изменения публичной функции
- Заменить стаб `get_reach_campaigns_daily_stat()` на полную реализацию:
  вызывает `_fetch_reach_campaigns_stat_for_period`, собирает DataFrame по `REACH_CAMPAIGNS_STAT_COLUMNS`

### 5. Изменения в существующем коде
- Обновить docstring модуля: убрать пометку заглушки

## Порядок реализации

1. Добавить `_parse_zip_reach_stat(zip_bytes, day)` рядом с `_parse_zip_campaigns_stat`
2. Добавить метод `_fetch_reach_campaigns_stat_for_period()` в класс `OzonPerformanceClient`
3. Заменить стаб `get_reach_campaigns_daily_stat()` на полную реализацию
4. Обновить docstring модуля
5. Создать `smoke_tests/test_reach_campaigns_daily_stat.py`, запустить,
   верифицировать CSV-структуру для `NO_GROUP_BY` и наличие колонки `Охват`

## Проверка

- [ ] `get_reach_campaigns_daily_stat("2024-04-20", "2026-04-24", "2026-04-25")`
      возвращает DataFrame с колонками `["date", "campaign_id", "views", "clicks", "reach", "money_spent"]`
- [ ] `reach > 0` для всех строк
- [ ] При отсутствии данных — пустой DataFrame с правильными колонками
- [ ] Предыдущие функции работают без изменений
