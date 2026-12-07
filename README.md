# Крипто-бурмалда

Telegram-бот із вбудованим вікном (Telegram Mini App) для перегляду курсів криптовалют.
Дані — [CoinGecko API](https://docs.coingecko.com). Проєкт реалізує ТЗ і технічний проєкт «Крипто-бурмалда».

**Команда:** Крюков Дмитро Олегович (бот, сервер), Прокопчук Іван Сергійович (Mini App)

## Структура (ТП 2.3)

```
crypto-monitor/
├── backend/
│   ├── main.py              точка входу: бот + вебсервер
│   ├── config.py            налаштування з .env
│   ├── bot_handlers.py      команди бота
│   ├── api.py               WebApi для Mini App
│   ├── models.py            класи даних
│   ├── services/
│   │   ├── coin_service.py      курси, пошук, графік, кеш/резервні дані
│   │   ├── favorites_service.py обрані монети
│   │   └── i18n.py              локалізація
│   ├── data/
│   │   ├── coingecko_client.py  запити до CoinGecko
│   │   ├── cache.py             кеш у пам’яті (5 хв)
│   │   └── repository.py        база даних SQLite
│   └── locales/  uk.json, en.json
├── webapp/   index.html, style.css, app.js, mock-data.json
├── .env.example
└── requirements.txt
```

## Запуск

1. Python 3.11+, потім:
   ```bash
   python -m venv venv
   venv\Scripts\activate          # macOS/Linux: source venv/bin/activate
   pip install -r requirements.txt
   ```
2. Скопіювати `.env.example` у `.env` і заповнити `BOT_TOKEN` (від @BotFather) та `COINGECKO_API_KEY` (Demo-ключ).
3. Запустити з кореня проєкту:
   ```bash
   python -m backend.main
   ```
   Під час першого запуску створюється файл бази `bot.db` (він у `.gitignore`).

### Mini App у Telegram

Telegram відкриває вікно лише за HTTPS-адресою. Під час розробки: `ngrok http 8000` → адресу `https://...ngrok-free.app` вписати в `WEBAPP_URL` у `.env` → перезапустити бота. З’явиться кнопка під `/start` і кнопка меню біля поля введення.

### Розробка вікна в браузері

- Запустити бота (`python -m backend.main`) і відкрити http://localhost:8000 — вікно отримує реальні дані.
- Або відкрити `webapp/index.html` через Live Server — тоді дані з `mock-data.json`.
- Особисті запити (обране, мова) поза Telegram відхиляються (401). Для розробки можна вписати свій Telegram ID у `DEV_TELEGRAM_ID` у `.env`. **У робочій версії залишати порожнім.**

## Команди бота (ТП 5.1)

| Команда | Що робить |
|---|---|
| `/start` | вітання, коротка інструкція, кнопка вікна |
| `/help` | міні-інструкція |
| `/price <запит>` | курс і зміна за 24 год; пошук за частковим збігом (`/price bitc`), інші збіги кнопками, «☆ До обраних» |
| `/top` | 10 найпопулярніших монет |
| `/fav` | обрані монети з курсами, кнопки ✕ для видалення |
| `/lang` | українська / English |

## WebApi для Mini App (ТП 3.5)

Усі відповіді мають формат:

```json
{ "data": ..., "updated_at": "2026-12-07T14:35:00Z", "is_stale": false }
```

`updated_at` — коли дані отримано з CoinGecko; `is_stale: true` — API недоступний, показано останні збережені дані. За цими полями вікно виводить «Дані станом на ГГ:ХХ».

| Метод | Адреса | `data` |
|---|---|---|
| GET | `/api/coins/top?limit=20` | список монет |
| GET | `/api/search?q=bitc` | до 5 монет, найкращий збіг першим (порожній список — нічого не знайдено) |
| GET | `/api/coins/{id}` | одна монета |
| GET | `/api/coins/{id}/chart?period=7d` | точки графіка; `period`: `1d`, `7d`, `30d`, `1y` |
| GET | `/api/favorites` | обрані монети з курсами |
| POST | `/api/favorites` + тіло `{"coin_id": "bitcoin"}` | оновлений список обраних |
| DELETE | `/api/favorites` + тіло `{"coin_id": "bitcoin"}` | оновлений список обраних |
| GET | `/api/settings/language` | `{"language": "uk"}` |
| PUT | `/api/settings/language` + тіло `{"language": "en"}` | `{"language": "en"}` |

Монета: `{ "id", "symbol", "name", "image", "price", "change_24h" }`. Точка графіка: `{ "timestamp" (мс), "price" }`.

Запити до обраного й мови мають заголовок `X-Telegram-Init-Data: Telegram.WebApp.initData` — за ним сервер визначає користувача.

Помилки: `400` — закороткий запит / неправильний період / мова, `401` — немає даних Telegram, `404` — монету не знайдено, `503` — API недоступний і збережених даних немає.

## Як працюємо з Git

- `main` — завжди робоча версія.
- Кожна задача — окрема гілка: `git checkout -b feature/назва`.
- Готово → `git push` → Pull Request → інший учасник переглядає → merge.

## Задачі

**Бот і сервер**
- [x] Курс і зміна за добу, список популярних монет
- [x] Пошук за частковим збігом, «нічого не знайдено»
- [x] Обране (БД SQLite)
- [x] Локалізація uk / en
- [x] Міні-інструкція
- [x] Кеш 5 хв і резервні дані з часом актуальності
- [x] WebApi для вікна, графік ціни

**Mini App**
- [ ] Перейти на формат `{data, updated_at, is_stale}` і адресу `/api/coins/top`
- [ ] Рядок «Дані станом на ГГ:ХХ»
- [ ] Пошук через `/api/search` + «нічого не знайдено»
- [ ] Сторінка монети з графіком (Chart.js), періоди 1д/7д/30д/1р
- [ ] Екран «Обране», кнопка додавання/видалення
- [ ] Перемикач мови UA / EN

**Загальне**
- [ ] Тестування за таблицею 7.1 ТП
- [ ] Презентація до захисту
