# Крипто-монітор

Telegram-бот із вбудованим вікном (Telegram Mini App) для перегляду курсів криптовалют.
Дані — [CoinGecko API](https://docs.coingecko.com).

**Команда:** Крюков Дмитро Олегович, Прокопчук Іван Сергійович

## Структура

```
crypto-monitor/
├── backend/            # бот + сервер
│   ├── main.py         # точка входу: запускає бота і сервер разом
│   ├── config.py       # налаштування з .env
│   ├── coingecko.py    # запити до CoinGecko + кеш (5 хв)
│   ├── bot_handlers.py # команди бота
│   └── api.py          # API для Mini App
├── webapp/             # вікно Mini App (HTML/CSS/JS)
│   ├── index.html
│   ├── style.css
│   ├── app.js
│   └── mock-data.json  # тестові дані, якщо сервер не запущено
├── .env.example
└── requirements.txt
```

## Запуск

1. Встановити Python 3.11+.
2. Створити віртуальне середовище й встановити залежності:
   ```bash
   python -m venv venv
   # Windows:  venv\Scripts\activate
   # macOS/Linux:  source venv/bin/activate
   pip install -r requirements.txt
   ```
3. Скопіювати `.env.example` у `.env` і заповнити:
   - `BOT_TOKEN` — у [@BotFather](https://t.me/BotFather) створити бота командою `/newbot`;
   - `COINGECKO_API_KEY` — безкоштовний Demo-ключ на coingecko.com.
4. Запустити з кореня проєкту:
   ```bash
   python -m backend.main
   ```
5. Написати боту `/start`, `/price btc`, `/top`.

### Mini App

Telegram відкриває Mini App лише за HTTPS-адресою. Під час розробки:

1. Запустити бота (крок 4).
2. В іншому терміналі: `ngrok http 8000`.
3. Отриману адресу `https://....ngrok-free.app` вписати в `WEBAPP_URL` у `.env` і перезапустити бота.
4. У боті з'явиться кнопка «Відкрити Крипто-монітор».

Щоб просто подивитися верстку в браузері без бота: `python -m backend.main` і відкрити http://localhost:8000.
Або без сервера взагалі: у папці `webapp` виконати `python -m http.server` і відкрити http://localhost:8000 (підтягнуться дані з `mock-data.json`).

## API для Mini App

| Запит | Відповідь |
|---|---|
| `GET /api/coins?limit=10` | список монет: `id, symbol, name, image, price, change_24h` |
| `GET /api/price/{coin}` | `id, price, change_24h` (coin — `btc` або `bitcoin`) |

## Як працюємо з Git

- `main` — завжди робоча версія.
- Кожна задача — окрема гілка: `git checkout -b feature/назва`.
- Готово → `git push` → Pull Request на GitHub → інший учасник переглядає → merge.

## Задачі

**Бот і сервер**
- [x] `/start`, `/help`, `/price`, `/top`
- [x] Кеш запитів до CoinGecko
- [ ] Конвертер `/convert 0.5 btc usd`
- [ ] База даних (користувачі, сповіщення)
- [ ] Цінові сповіщення + фонова перевірка раз на 5 хв
- [ ] API для графіка ціни

**Mini App**
- [x] Список монет із пошуком
- [ ] Сторінка монети (натиснув на монету → деталі)
- [ ] Конвертер
- [ ] Графік ціни (Chart.js)
- [ ] Форма створення сповіщення

**Загальне**
- [ ] Тестування
- [ ] Презентація до захисту
