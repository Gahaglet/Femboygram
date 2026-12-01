# Femboygram

**Femboygram** — неофициальный форк Telegram-клиента для iOS на базе
[AyuGram-iOS](https://github.com/mapix3/AyuGram-iOS) (ветка `standard`).
Репозиторий содержит только overlay: иконки, Swift-модули, патчи и CI. Исходники
базового клиента не копируются и не распространяются здесь — workflow клонирует
их сам на закреплённом коммите.

> **Важно.** Это не официальный клиент Telegram. Используйте его на свой риск.
> «Визуальный кошелёк» меняет только отображение баланса на устройстве: это не
> настоящие Stars/TON, их нельзя потратить или вывести. Перед установкой IPA
> нужно подписать своим сертификатом (AltStore, SideStore, Sideloadly, ESign,
> Feather или TrollStore).

<p align="center">
  <img src="icon.png" width="160" alt="Femboygram icon">
</p>

## Происхождение и брендинг

Femboygram основан на [AyuGram-iOS](https://github.com/mapix3/AyuGram-iOS)
(ветка `standard`), который, в свою очередь, построен на Swiftgram и
Telegram-iOS. Это указано здесь, в документации, для прозрачности и соблюдения
GPL-2.0. В самом приложении унаследованные функции и разделы называются только
**Femboygram**: интерфейс не упоминает AyuGram или Swiftgram. Технические
идентификаторы (bundle id по умолчанию, URL обновлений, имена ключей настроек)
могут сохранять старые имена, но не выводятся пользователю как название
клиента.

## Возможности

- **Ghost Mode** — не отправляет `messages.setTyping`, перехватывает
  `messages.readHistory` и `stories.readStories`. Прочитанные чаты отмечаются
  вручную кнопкой «Прочитать».
- **История без удалений** — удалённые сообщения остаются с бейджем `deleted`,
  правки сохраняются, самоуничтожающиеся медиа сохраняются локально без
  уведомления о просмотре и скриншоте.
- **Визуальный кошелёк** — локально показывает заданные балансы Stars и TON,
  открывает ателье подарков с обычными и редкими подарками. Всё это только
  отображение.
- **JS-плагины** — импорт `.js` через `UIDocumentPicker` или буфер обмена,
  хуки `onOutgoingMessage(text)` и `onIncomingMessage(text)`.
- **Femboygram AI** — DeepSeek (`https://api.deepseek.com/chat/completions`,
  модели `deepseek-flash`, `deepseek-v4-pro`, а также legacy `deepseek-chat` и
  `deepseek-reasoner`) или любой OpenAI-совместимый сервер. Свой system prompt,
  AI-роль для конкретного чата по долгому нажатию на кнопку отправки.
- **Chat TL;DR** — команда `/tldr <текст>` в поле ввода: AI возвращает краткую
  выжимку и отправляет её в чат.
- **Femboygram Pink/Neon** — розово-неоновая тема экранов Femboygram.
- **Брендинг** — имя `Femboygram`, полный набор иконок iPhone/iPad и 29
  альтернативных иконок, включая иконки Apple Watch и внутриэкранные значки.

## Меню Femboygram

Экран настроек открывается из профиля по строке **Femboygram** и начинается
сразу с разделов — верхний баннер убран. Раздел донатов удалён. В блоке
«О программе» есть пункт **Credits** с авторами: ведущий разработчик
**DeepSeek V4.1 Flash**, соавтор **Gahaglet**, друг создателя **Elvix**.

Пункт «Связаться с разработчиком» открывает
[@Maimai_Ogsell](https://t.me/Maimai_Ogsell), а «Канал с обновлениями» —
[@femboygram149](https://t.me/femboygram149).

## Что понадобится

- Аккаунт GitHub и GitHub Actions (сборка идёт на macOS-раннере).
- `api_id` и `api_hash` приложения Telegram — получите на
  <https://my.telegram.org/apps>.
- `APP_BUNDLE_ID` — уникальный идентификатор, например
  `com.yourname.Femboygram`.
- `APPLE_TEAM_ID` — 10-символьный Team ID из Apple Developer.
- Для установки — подписывающий инструмент и ваш сертификат.

`api_id` и `api_hash` **никогда не коммитьте**. В репозитории лежит только
шаблон `build-system/template_minimal_development_configuration.json` с
плейсхолдерами.

## Быстрый старт: сборка в GitHub Actions

1. **Форкните этот репозиторий** (или создайте пустой репозиторий и запушьте
   содержимое `Femboygram/`).
2. **Добавьте секреты** в `Settings → Secrets and variables → Actions`:

   | Секрет | Значение |
   | --- | --- |
   | `TELEGRAM_API_ID` | число из my.telegram.org |
   | `TELEGRAM_API_HASH` | 32 hex-символа из my.telegram.org |
   | `APP_BUNDLE_ID` | ваш bundle id, например `com.nick.Femboygram` |
   | `APPLE_TEAM_ID` | 10-символьный Team ID |

3. **Запустите workflow**: `Actions → Build Femboygram IPA → Run workflow`.
   Можно выбрать `release_arm64` или `debug_arm64`.
   По умолчанию сборка идёт на `xcode-27` (macOS 27 + Xcode 27.1). Если нужен
   другой раннер, создайте переменную репозитория `FEMBOYGRAM_RUNNER`
   (`Settings → Secrets and variables → Actions → Variables`) с его label.
   `macos-latest` сейчас указывает на macOS 26/Xcode 26 и для этого проекта
   не подходит по умолчанию.
4. Дождитесь окончания сборки (обычно 40–90 минут; первый запуск дольше).
5. Скачайте артефакт `Femboygram-unsigned-<номер>` и распакуйте его. Внутри:
   - `Femboygram-unsigned.ipa` — неподписанный IPA;
   - `build-manifest.json` — версия, коммит базы, Xcode, Bazel, SHA-256.
6. **Подпишите IPA** своим сертификатом:
   - [AltStore](https://altstore.io/) / [SideStore](https://sidestore.io/) —
     добавьте IPA как источник;
   - [Sideloadly](https://sideloadly.io/) — перетащите IPA, укажите Apple ID;
   - ESign / Feather — импортируйте IPA и подпишите;
   - TrollStore — установите IPA напрямую на поддерживаемой версии iOS.
7. Установите подписанный IPA на устройство.

Workflow сам клонирует `mapix3/AyuGram-iOS` на коммите
`0d1bc5b6392ff3eeae7ff66f198c8eca8bfeeea9`, инициализирует сабмодули,
применяет overlay, собирает device-IPA без provisioning profile и встраивает
app-group entitlements, которые нужны инструментам переподписи.

## Локальная сборка

Нужен macOS с Xcode и установленным Python 3.10+. Полная инструкция —
[`docs/BUILD.md`](docs/BUILD.md). Кратко:

```bash
# 1. Клонируйте базовый клиент вместе с сабмодулями
git clone --recursive https://github.com/mapix3/AyuGram-iOS.git ayugram
cd ayugram
git checkout 0d1bc5b6392ff3eeae7ff66f198c8eca8bfeeea9

# 2. Примените overlay из этого репозитория
python3 /path/to/Femboygram/scripts/apply_overlay.py --source .

# 3. Скопируйте шаблон конфигурации и вставьте api_id/api_hash
cp /path/to/Femboygram/build-system/template_minimal_development_configuration.json \
   ~/femboygram-config.json
$EDITOR ~/femboygram-config.json

# 4. Соберите IPA
python3 /path/to/Femboygram/ci/femboygram_ci.py \
  --source . \
  --root /path/to/Femboygram \
  --configuration ~/femboygram-config.json \
  --output artifacts
```

`femboygram_ci.py` проверит формат конфигурации, применит overlay, скачает
Bazel, сгенерирует Xcode-проект, соберёт `release_arm64`, проверит IPA и встроит
app-group entitlements. Готовый файл — `artifacts/Femboygram-unsigned.ipa`.
Вместо `--configuration` можно задать `TELEGRAM_API_ID`, `TELEGRAM_API_HASH`,
`APP_BUNDLE_ID` и `APPLE_TEAM_ID` в переменных окружения — они имеют приоритет
только при отсутствии `--configuration`.

### Переменные окружения для локальной сборки

```bash
export TELEGRAM_API_ID=123456
export TELEGRAM_API_HASH=0123456789abcdef0123456789abcdef
export APP_BUNDLE_ID=com.example.Femboygram
export APPLE_TEAM_ID=ABCDE12345
export FEMBOYGRAM_BAZEL_CACHE="$HOME/telegram-bazel-cache"  # необязательно
```

Если Xcode на машине отличается от версии в `versions.json`, скрипт сам
добавит `--overrideXcodeVersion` и запишет фактическую версию в манифест.

## Структура репозитория

```
.github/workflows/build_ipa.yml   сборка IPA в GitHub Actions
build-system/                     шаблон конфигурации
ci/femboygram_ci.py               оркестратор сборки
ci/femboygram_sideload.py         app-group entitlements для переподписи
ci/verify_ipa.py                  структурная проверка IPA
ci/check_overlay.py               проверка overlay до сборки
overlay/Swiftgram/Femboygram/     Swift-модуль Femboygram
overlay/Telegram/Telegram-iOS/    иконки и asset catalog
overlay/submodules/TelegramUI/... composer-патч (AI, /tldr, long-press)
scripts/apply_overlay.py          идемпотентные патчи базового клиента
scripts/generate_app_icons.py     генерация иконок из icon-source.jpg
tests/                            быстрые Python-тесты
docs/                             сборка, функции, плагины
```

## Документация

- [`docs/BUILD.md`](docs/BUILD.md) — локальная сборка, Xcode, Bazel, кэш,
  переподпись и типовые ошибки.
- [`docs/FEATURES.md`](docs/FEATURES.md) — Ghost Mode, история, кошелёк, AI,
  TL;DR, тема и плагины.
- [`docs/PLUGINS.md`](docs/PLUGINS.md) — формат JS-плагинов и примеры.

## Ограничения

- Проект собирается только на macOS: нужны Xcode, `actool`, `codesign` и Bazel.
- Для GitHub Actions нужен раннер с Xcode 27 (по умолчанию `xcode-27`). Workflow
  выбирает точную версию из `versions.json`; если её нет, берёт самый новый
  Xcode и собирает с `--overrideXcodeVersion`. Label можно переопределить
  переменной `FEMBOYGRAM_RUNNER`.
- Workflow сам освобождает диск, ставит Metal toolchain и `ccache`, а также
  сохраняет Bazel-кэш даже после неудачной сборки.
- Upstream может изменить якоря патчей. `scripts/apply_overlay.py` падает
  громко, если ожидаемый фрагмент не найден, вместо тихой сборки без функций.
- `api_id`/`api_hash` — ваши личные данные. Не публикуйте их и не используйте
  чужие.
- Визуальные балансы и подарки не являются реальными активами.

## Лицензия и благодарности

Код распространяется по **GPL-2.0** (см. [`LICENSE`](LICENSE)). Проект основан
на [AyuGram-iOS](https://github.com/mapix3/AyuGram-iOS) и
[Telegram-iOS](https://github.com/TelegramMessenger/Telegram-iOS). Telegram —
торговая марка Telegram FZ-LLC; этот форк не связан с Telegram и AyuGram.
Подробности — в [`NOTICE.md`](NOTICE.md).
