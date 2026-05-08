# Plan: get_ads_daily_stat

## Контекст

На основании спецификации `specs/03_spec_get_ads_daily_stat.md`.

## Изменения в `ozon_performance.py`

### 1. Новые константы
- Нет — `ADS_STAT_COLUMNS` уже объявлена в scaffold

### 2. Новые модуль-уровневые функции
- `_parse_zip_ads_stat(zip_bytes, day)` — парсит строки баннеров из ZIP/CSV:
  - Пропускает строку 0 (метаданные), строку 1 (заголовки), строку `Всего`
  - Для каждой строки-баннера: маппит поля → dict с `date`, `campaign_id`,
    `ad_id`, `ad_name`, `views`, `clicks`, `money_spent`
  - Пропускает строки с нулевыми `views` и `clicks`

### 3. Новые приватные методы клиента
- `OzonPerformanceClient._fetch_ads_stat_for_period(date_from, date_to)` —
  оркестрирует цикл день × батч, аналогично `_fetch_campaigns_stat_for_period`,
  использует `_parse_zip_ads_stat` вместо `_parse_zip_campaigns_stat`

### 4. Изменения публичной функции
- Заменить стаб `get_ads_daily_stat()` на полную реализацию:
  вызывает `_fetch_ads_stat_for_period`, собирает DataFrame по `ADS_STAT_COLUMNS`

### 5. Изменения в существующем коде
- Обновить docstring модуля: убрать пометку заглушки для `get_ads_daily_stat`

## Порядок реализации

1. Добавить `_parse_zip_ads_stat(zip_bytes, day)` рядом с `_parse_zip_campaigns_stat`
2. Добавить метод `_fetch_ads_stat_for_period()` в класс `OzonPerformanceClient`
3. Заменить стаб `get_ads_daily_stat()` на полную реализацию
4. Обновить docstring модуля
5. Создать `test_ads_daily_stat.py`, запустить, верифицировать структуру CSV-строк
   (формат `День`, пустой `ad_id`)

## Проверка

- [ ] `get_ads_daily_stat("2026-04-24", "2026-04-25")` возвращает DataFrame
      с колонками `["date", "campaign_id", "ad_id", "ad_name", "views", "clicks", "money_spent"]`
- [ ] Одна строка на баннер × день (только ненулевые)
- [ ] Сумма `views` по кампании × день ≈ значению из `get_campaigns_daily_stat`
- [ ] При отсутствии данных — пустой DataFrame с правильными колонками
- [ ] `get_campaigns_daily_stat()` и `get_campaigns_dict()` работают без изменений
