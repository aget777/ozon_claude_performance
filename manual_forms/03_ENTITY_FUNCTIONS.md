# Сущности и функции — {API_NAME}

Заполняется после основной анкеты (`01_NEW_PROJECT_QUESTIONNAIRE.md`).
Один файл на проект. Скопируй блок функции нужное количество раз.

---

## Функции

### Функция 1

```
Fn1. Имя функции (snake_case):
     get_campaigns_dict

Fn2. Тип:
     [ x] Справочник  — уникальные сущности с атрибутами, без дат


Fn4. Справочник рекламных кампаний

Fn5.  campaign_id, campaign_name,

```

---

### Функция 2

```

Fn1. Имя функции (snake_case):
     get_campaigns_daily_stat


Fn2. Тип:

     [x ] Статистика  — метрики по дням, date_from / date_to


Fn4. Статистика по рекламным кампаниям БЕЗ охватов в разбивке по дням

Fn5.  date, campaign_id, views, clicks, money_spent


```

---

### Функция 3 

```
Fn1. Имя функции (snake_case):
     get_ads_daily_stat


Fn2. Тип:

     [x ] Статистика  — метрики по дням, date_from / date_to


Fn4.  Статистика по рекламным объявлениям БЕЗ охватов в разбивке по дням

Fn5. date, campaign_id, ad_id, ad_name, views, clicks, money_spent
```

---

### Функция 4 

```
Fn1. Имя функции (snake_case):
     get_reach_campaigns_daily_stat


Fn2. Тип:

     [ x] Охват       — кумулятивная метрика, global_start_date + date_from / date_to


Fn4. Статистика по рекламным кампаниям c учетом охватов накопительным итогом в по дням

Fn5.  date, campaign_id, views, clicks, reach, money_spent
```


### Функция 5

```
Fn1. Имя функции (snake_case):
     get_reach_ads_daily_stat


Fn2. Тип:

     [x ] Охват       — кумулятивная метрика, global_start_date + date_from / date_to


Fn4. Статистика по рекламным объявлениям c учетом охватов накопительным итогом в по дням

Fn5.  date, campaign_id, ad_id, ad_name, views, clicks, reach, money_spent
```

### Функция 6

```
Fn1. Имя функции (snake_case):
     get_video_ads_daily_stat


Fn2. Тип:

     [ x] Охват       — кумулятивная метрика, global_start_date + date_from / date_to


Fn4. Статистика по видео статистике по рекламным объявлениям c учетом охватов накопительным итогом в по дням

Fn5. date, views, viewable_views,clicks,reach,quartile_25,quartile_50,quartile_75,quartile_100,views_with_sound,money_spent
```