# 📦 Telegram Chat Importer

Инструмент для восстановления переписки в Telegram — импортирует экспортированный JSON обратно в чат.

---

## 📁 Структура проекта

```
telegram_import/
├── telegram_import.py      — импорт чата из result.json обратно в Telegram
├── delete_imported.py      — удаление импортированных сообщений
├── config.ini              — твои API ключи (создай из config_template.ini)
├── config_template.ini     — шаблон конфига
├── requirements.txt        — зависимости Python
└── README.md               — эта инструкция
```

---

## ⚙️ Установка

### 1. Получи API ключи
1. Зайди на https://my.telegram.org/apps
2. Войди в свой аккаунт Telegram
3. Создай приложение (название и платформа — любые)
4. Скопируй `api_id` и `api_hash`

### 2. Настрой config.ini
Скопируй `config_template.ini` → `config.ini` и вставь свои ключи:
```ini
[API]
api_id = 12345678
api_hash = abcdef1234567890abcdef1234567890
```

### 3. Установи зависимости
```powershell
pip install -r requirements.txt
```

---

## 📤 Экспорт чата из Telegram

1. Открой **Telegram Desktop** (не мобильное!)
2. Зайди в нужный чат
3. Нажми три точки (⋮) → **Export chat history**
4. Выбери формат **JSON**
5. Поставь галочки на **все типы файлов**, размер — максимальный
6. Нажми Export

Получишь папку с `result.json` и медиафайлами.

---

## 🚀 Использование

### Импорт чата
```powershell
# Обычный импорт
python telegram_import.py --path "C:\Users\zip\Downloads\Telegram Desktop\chat" --peer "+4915231603943"

# Тест без финального коммита
python telegram_import.py --path "..." --peer "+4915231603943" --test_only

# Импортировать только первые N сообщений
python telegram_import.py --path "..." --peer "+4915231603943" --limit 100
```

### Удаление импортированных сообщений
```powershell
# Тест — показать сколько найдено, ничего не удалять
python delete_imported.py --peer "+4915231603943" --test_only

# Удалить только у себя
python delete_imported.py --peer "+4915231603943"

# Удалить у обоих участников
python delete_imported.py --peer "+4915231603943" --for_everyone

# Проверить только последние N сообщений
python delete_imported.py --peer "+4915231603943" --limit 1000
```

---

## ⚠️ Важные нюансы

- **Импортированные сообщения видны у обоих** участников и помечены как импортированные
- **При экспорте** обязательно выбери все типы файлов — иначе импорт упадёт с ошибкой
- **`tgcrypto`** ускоряет работу за счёт нативного шифрования — рекомендуется
- При первом запуске Telegram попросит ввести номер телефона и код — это нормально, сессия сохранится в файл `tg_session.session`

---

## ❓ Частые проблемы

| Ошибка | Решение |
|--------|---------|
| `KeyError: 'API'` | Переименуй `config_template.ini` в `config.ini` и заполни ключи |
| `File not included...` | При экспорте не были выбраны все типы файлов — экспортируй заново |
| `FloodWait` | Telegram просит подождать — скрипт сам обработает и продолжит |
| `peer not found` | Проверь номер телефона — без пробелов, с `+` и кодом страны |
