# 📦 Telegram Chat Importer

A tool for restoring Telegram chat history — imports exported JSON back into a chat.

---

## 📁 Project Structure

```
telegram_import/
├── telegram_import.py      — imports chat from result.json back into Telegram
├── delete_imported.py      — deletes imported messages
├── config.ini              — your API keys (create from config_template.ini)
├── config_template.ini     — config template
├── requirements.txt        — Python dependencies
└── README.md               — this guide
```

---

## ⚙️ Setup

### 1. Get API keys
1. Go to https://my.telegram.org/apps
2. Log in with your Telegram account
3. Create an application (name and platform can be anything)
4. Copy `api_id` and `api_hash`

### 2. Configure config.ini
Copy `config_template.ini` → `config.ini` and fill in your keys:
```ini
[API]
api_id = 12345678
api_hash = abcdef1234567890abcdef1234567890
```

### 3. Install dependencies
```powershell
pip install -r requirements.txt
```

---

## 📤 Exporting chat from Telegram

1. Open **Telegram Desktop** (not the mobile app!)
2. Go to the chat you want to export
3. Click the three dots (⋮) → **Export chat history**
4. Select **JSON** format
5. Check **all file types** and set size to maximum
6. Click Export

You'll get a folder containing `result.json` and media files.

---

## 🚀 Usage

### Import chat
```powershell
# Regular import
python telegram_import.py --path "..." --peer "number or @username"

# Test run without committing
python telegram_import.py --path "..." --peer "number or @username" --test_only

# Import only the first N messages
python telegram_import.py --path "..." --peer "number or @username" --limit 100
```

### Delete imported messages
```powershell
# Test — show how many found, delete nothing
python delete_imported.py --peer "number or @username" --test_only

# Delete only for yourself
python delete_imported.py --peer "number or @username"

# Delete for both participants
python delete_imported.py --peer "number or @username" --for_everyone

# Check only the last N messages
python delete_imported.py --peer "number or @username" --limit 1000
```

---

## ⚠️ Important notes

- **Imported messages are visible to both participants** and are marked as imported
- **When exporting**, make sure to select all file types — otherwise the import will fail
- **`tgcrypto`** speeds things up via native encryption — recommended
- On first run, Telegram will ask for your phone number and confirmation code — this is normal, the session will be saved to `tg_session.session`

---

## ❓ Common issues

| Error | Solution |
|-------|---------|
| `KeyError: 'API'` | Rename `config_template.ini` to `config.ini` and fill in the keys |
| `File not included...` | Not all file types were selected during export — re-export the chat |
| `FloodWait` | Telegram asks to wait — the script handles this automatically and continues |
| `peer not found` | Check the phone number — no spaces, include `+` and country code, or use @username |
| `OperationalError: no such column: version` | Delete `tg_session.session` and run again |
