# Codex Plugin Marketplace

Публичный каталог плагинов Codex. Сейчас в нём доступен
[Local Telegram Connector](https://github.com/HonkyMan/telegram-local-mcp).
Плагин ищет сообщения и чаты в выбранном Telegram-профиле, собирает контекст
непрочитанного и готовит черновики ответов. Он запускается локально на macOS и
Linux на ARM64 и x64.

## Установка

В Codex откройте **Plugins → Add marketplace** и добавьте адрес:

```text
https://github.com/HonkyMan/codex-plugin-marketplace.git
```

Откройте **Codex Plugin Marketplace → Local Telegram Connector → Install**.
В новом локальном чате попросите Codex настроить Telegram Local. Вход в Telegram
выполняется в локальном браузере.

Тот же каталог можно подключить из терминала:

```sh
codex plugin marketplace add https://github.com/HonkyMan/codex-plugin-marketplace.git
codex plugin add telegram-local-mcp@codex-plugin-marketplace
```

Для обновления каталога выполните `codex plugin marketplace upgrade codex-plugin-marketplace`.
Самостоятельные ZIP-пакеты опубликованы в [релизах плагина](https://github.com/HonkyMan/telegram-local-mcp/releases).

## Обновление каталога

[Манифест](.agents/plugins/marketplace.json) указывает на полный SHA сборочного
коммита в репозитории плагина и на путь к его пакету. Чтобы обновить плагин в
каталоге, замените SHA после публикации и проверки нового пакета. Сохраняйте
идентификатор `codex-plugin-marketplace`, по которому Codex находит подписку.
Проверьте манифест командой `python3 scripts/catalog.py`.
