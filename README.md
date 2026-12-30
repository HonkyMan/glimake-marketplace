# Glimake Marketplace

Публичный каталог плагинов Codex. Подключите его один раз, затем устанавливайте нужные плагины из карточек.

## Установка

1. В Codex откройте **Plugins → Add marketplace** и укажите [https://github.com/HonkyMan/glimake-marketplace.git](https://github.com/HonkyMan/glimake-marketplace.git).
2. Откройте **Glimake Marketplace**, выберите плагин и нажмите **Install**.
3. Откройте новый локальный чат и опишите задачу.

| Плагин | Возможности | Клиенты |
|---|---|---|
| [Local Telegram Connector](https://github.com/HonkyMan/telegram-local-mcp) | Поиск, история чатов, непрочитанные сообщения, просмотр выбранных вложений, управление локальным кэшем и черновики ответов. | macOS, Linux и Windows 11, ARM64 и x64 |
| [VPS Security](https://github.com/HonkyMan/vps-security) | Проверка и подготовка Ubuntu Server 24.04 LTS. Пример запроса — «Купил сервер, подготовь его под VPN». Данные доступа вводятся в локальном окне. | macOS, Linux и Windows, ARM64 и x64 |

Если каталог уже подключён, обновите его для получения новых записей. Новый плагин появится в списке доступных для установки. Каждый плагин устанавливается отдельно.

Для всех платформ используется одна карточка Local Telegram Connector. Если плагин установлен из этого Git-каталога, при запуске Codex проверяет обновления в фоне. После загрузки обновления откройте новый локальный чат и проверьте версию через `telegram_status`.

В [версии 0.5.0](https://github.com/HonkyMan/telegram-local-mcp/releases/tag/v0.5.0) можно попросить агента сверить сумму в PDF, прочитать таблицу или рассмотреть фотографию. При просмотре истории файлы не скачиваются. Перед открытием убедитесь, что у вас есть права и согласие на передачу выбранного содержимого поставщику модели.

Плагин повторно проверяет доступ в Telegram и использует зашифрованные локальные копии. По умолчанию отводится 5 ГиБ на все профили, до 100 МиБ на файл. Плагин удаляет копии через 30 дней после последнего использования или раньше, если нужно освободить место. Можно попросить показать размер кэша, изменить лимиты или очистить данные чата. См. [форматы, временные оригиналы и настройки кэша](https://github.com/HonkyMan/telegram-local-mcp/blob/v0.5.0/docs/attachments.md).

Обычный статус читает только локальный реестр профилей. Задержка системного хранилища больше не блокирует сервер MCP. Если `initialized` равен `null`, состояние сессии неизвестно. Для [проверки сохранённой сессии](https://github.com/HonkyMan/telegram-local-mcp/blob/v0.5.0/docs/install.md#status-and-credential-checks) используйте `telegram_status(verify_credentials=true)`. Система может запросить доступ к хранилищу.

Файлы для Windows распространяются без подписи Authenticode. Политика устройства может ограничить их запуск. На Windows 11 ARM64 для запуска из каталога нужна встроенная эмуляция x64.

### Codex CLI

Для первой регистрации и установки выбранного плагина используйте

```sh
codex plugin marketplace add https://github.com/HonkyMan/glimake-marketplace.git
codex plugin add vps-security@glimake-marketplace
```

Для Telegram команда установки — `codex plugin add telegram-local-mcp@glimake-marketplace`. Чтобы проверить обновления существующей подписки, выполните `codex plugin marketplace upgrade glimake-marketplace`.

## Для сопровождающих

В [манифесте](.agents/plugins/marketplace.json) сохраняйте идентификатор `glimake-marketplace`. Одна запись соответствует одному опубликованному репозиторию `HonkyMan/<имя плагина>`. Для установки используется `git-subdir` с путём `./packages/<имя плагина>` и полным SHA коммита готовой сборки. Тег `codex-package-vX.Y.Z` должен указывать на этот коммит. Тег `vX.Y.Z` предназначен для исходников.

Перед обновлением убедитесь, что релиз опубликован. Укажите SHA пакета в манифесте и выполните `--record` для нужной версии. Команда берёт текст карточки и ключевые слова из проверенного `plugin.json`, а пути, права и SHA-256 файлов записывает в [опись пакетов](packages.lock.json). Проверьте изменения обоих файлов. Пример для VPS Security приведён ниже.

```sh
python3 scripts/catalog.py --record vps-security 0.1.9
git diff -- .agents/plugins/marketplace.json packages.lock.json
python3 -m unittest discover -s scripts -p 'test_*.py'
python3 scripts/catalog.py --install vps-security
```

В PR включите манифест, проверенную опись и необходимые изменения документации. CI сверяет теги, содержимое пакетов и тексты карточек. Для изменённых записей он проверяет видимость в Codex до установки и состав установленного плагина в чистом профиле. Для возврата к предыдущей версии восстановите проверенную пару из манифеста и описи.

Ручные загрузки доступны на страницах релизов [Telegram](https://github.com/HonkyMan/telegram-local-mcp/releases) и [VPS Security](https://github.com/HonkyMan/vps-security/releases).
