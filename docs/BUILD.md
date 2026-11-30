# Сборка Femboygram

Инструкция для локальной сборки на macOS. GitHub Actions использует тот же
оркестратор (`ci/femboygram_ci.py`), поэтому шаги совпадают.

## Требования

- macOS 14 или новее (рекомендуется macOS 15/26).
- Xcode с iOS SDK. Версия из `versions.json` базового клиента не обязательна:
  скрипт определит фактическую и передаст `--overrideXcodeVersion`.
  Для Xcode 26+ отдельно ставится Metal toolchain:
  `xcodebuild -downloadComponent MetalToolchain`.
- Python 3.10+.
- `ccache` из Homebrew: `brew install ccache`.
- Свободное место: 40–60 ГБ на первый build (Bazel-кэш и TDLib).
- Стабильный интернет: Bazel скачивает зависимости и собственный бинарник.

Проверьте инструменты:

```bash
xcodebuild -version
xcrun --sdk iphoneos --show-sdk-version
python3 --version
ccache --version
```

Если Xcode только что установлен:

```bash
sudo xcode-select -s /Applications/Xcode.app
sudo xcodebuild -license accept
```

## GitHub Actions

Workflow `.github/workflows/build_ipa.yml` рассчитан на стандартный раннер
`xcode-27` (macOS 27 + Xcode 27.1). Чтобы использовать другой label, задайте
переменную репозитория `FEMBOYGRAM_RUNNER`:

`Settings → Secrets and variables → Actions → Variables → New repository variable`

Перед сборкой workflow:

1. клонирует overlay и базовый клиент на закреплённом коммите;
2. выбирает Xcode из `versions.json` (или самый новый и `--overrideXcodeVersion`);
3. освобождает диск, оставляя выбранный Xcode;
4. ставит Metal toolchain и `ccache`;
5. запускает тесты overlay и проверку якорей;
6. собирает IPA и сохраняет Bazel-кэш даже при ошибке.

Секреты `TELEGRAM_API_ID`, `TELEGRAM_API_HASH`, `APP_BUNDLE_ID` и
`APPLE_TEAM_ID` добавляются в `Settings → Secrets and variables → Actions →
Secrets`. Готовый файл скачивается из артефакта
`Femboygram-unsigned-<номер>`.

## 1. Клонирование базы

Overlay не хранит исходники AyuGram. Клонируйте базовый репозиторий на
закреплённом коммите:

```bash
git clone --recursive https://github.com/mapix3/AyuGram-iOS.git ayugram
cd ayugram
git checkout 0d1bc5b6392ff3eeae7ff66f198c8eca8bfeeea9
git submodule update --init --recursive
```

Проверьте, что сабмодули инициализированы:

```bash
git submodule status --recursive
```

Строки не должны начинаться с `-`, `+` или `U`.

## 2. Применение overlay

Из корня этого репозитория:

```bash
python3 /path/to/Femboygram/scripts/apply_overlay.py --source /path/to/ayugram
```

Скрипт:

- копирует `overlay/` в базовый checkout;
- заменяет иконки и display strings на `Femboygram`;
- добавляет модуль `//Swiftgram/Femboygram`;
- патчит экран настроек, composer, update prompt и plugin hooks;
- проверяет, что базовый коммит совпадает с закреплённым.

Повторный запуск безопасен: все патчи идемпотентны. Если upstream изменил
якорь, скрипт завершится ошибкой `expected exactly one anchor` — это лучше, чем
собрать клиент без функций.

## 3. Конфигурация

```bash
cp /path/to/Femboygram/build-system/template_minimal_development_configuration.json \
   ~/femboygram-config.json
```

Заполните:

```json
{
  "bundle_id": "com.example.Femboygram",
  "api_id": "123456",
  "api_hash": "0123456789abcdef0123456789abcdef",
  "team_id": "ABCDE12345",
  "is_internal_build": "true",
  "is_appstore_build": "false",
  "appstore_id": "0",
  "app_specific_url_scheme": "tg",
  "premium_iap_product_id": "",
  "enable_siri": false,
  "enable_icloud": false,
  "sg_config": ""
}
```

`api_id`/`api_hash` выдаются на <https://my.telegram.org/apps>. Не коммитьте
этот файл. В CI те же значения приходят из GitHub Secrets.

## 4. Сборка через оркестратор

```bash
export FEMBOYGRAM_BAZEL_CACHE="$HOME/telegram-bazel-cache"

python3 /path/to/Femboygram/ci/femboygram_ci.py \
  --source /path/to/ayugram \
  --root /path/to/Femboygram \
  --configuration ~/femboygram-config.json \
  --output artifacts
```

Вместо `--configuration` можно задать `TELEGRAM_API_ID`, `TELEGRAM_API_HASH`,
`APP_BUNDLE_ID` и `APPLE_TEAM_ID` в переменных окружения. Флаг
`--configuration` имеет приоритет.

Скрипт выполняет:

1. проверку коммита и сабмодулей;
2. валидацию конфигурации (без вывода значений);
3. применение overlay;
4. подмену guard в `rules_apple`, чтобы unsigned-сборка не требовала профиль;
5. добавление флагов в `.bazelrc`;
6. скачивание Bazel из `versions.json` с проверкой SHA-256;
7. `generateProject --disableProvisioningProfiles`;
8. `build --configuration=release_arm64`;
9. проверку `Swiftgram.ipa` и копирование в `Femboygram-unsigned.ipa`;
10. встраивание app-group entitlements через `codesign -s -`;
11. запись `artifacts/build-manifest.json`.

Готовый файл: `artifacts/Femboygram-unsigned.ipa`.

## 5. Ручная сборка (если нужен контроль над командами)

Оркестратор делает примерно следующее:

```bash
# 1. Найти Bazel
python3 - <<'PY'
import sys
sys.path.insert(0, "build-system/Make")
from BazelLocation import locate_bazel
print(locate_bazel(".", None, None))
PY

# 2. Сгенерировать Xcode-проект
python3 -u build-system/Make/Make.py \
  --bazel=/path/to/bazel \
  --cacheDir="$HOME/telegram-bazel-cache" \
  --configurationPath="$HOME/femboygram-config.json" \
  --xcodeManagedCodesigning \
  --buildNumber=300001 \
  --overrideXcodeVersion \
  generateProject \
  --disableProvisioningProfiles

# 3. Собрать device IPA
python3 -u build-system/Make/Make.py \
  --bazel=/path/to/bazel \
  --cacheDir="$HOME/telegram-bazel-cache" \
  --configurationPath="$HOME/femboygram-config.json" \
  --xcodeManagedCodesigning \
  --buildNumber=300001 \
  --overrideXcodeVersion \
  build \
  --configuration=release_arm64
```

Для unsigned-сборки в `.bazelrc` должны быть строки:

```
build --//Telegram:disableProvisioningProfiles=true
build --features=disable_legacy_signing
build --@build_bazel_rules_swift//swift:copt=-no-warnings-as-errors
```

`femboygram_ci.py` добавляет их временно и восстанавливает `.bazelrc` в
`finally`, даже если сборка упала.

## 6. Переподпись IPA

Неподписанный IPA нельзя установить напрямую. Варианты:

### AltStore / SideStore

1. Установите AltStore/SideStore и настройте Apple ID.
2. Откройте IPA через приложение или добавьте его как источник.
3. Подпишите и установите.

### Sideloadly

1. Перетащите `Femboygram-unsigned.ipa` в Sideloadly.
2. Укажите Apple ID, устройство и нажмите Start.
3. Введите пароль приложения Apple ID, если попросит.

### ESign / Feather

1. Импортируйте IPA.
2. Выберите сертификат и профиль.
3. Подпишите и установите.

### TrollStore

TrollStore устанавливает IPA без подписи на поддерживаемых версиях iOS. Не
используйте этот способ на устройствах, где TrollStore не поддерживается.

App group `group.<bundle_id>` уже встроен в бинарники. Инструменты переподписи
прочитают его и создадут общий контейнер. Если инструмент не умеет работать с
app group, расширения (уведомления, виджеты, шаринг) могут не получить доступ к
аккаунту.

## 7. Кэш и ускорение

- `FEMBOYGRAM_BAZEL_CACHE` — локальный disk cache Bazel. Держите его между
  сборками, например `$HOME/telegram-bazel-cache`.
- GitHub Actions кэширует `~/.cache/bazel`, `~/Library/Caches/bazel` и
  `~/telegram-bazel-cache` и сохраняет кэш даже после неудачной сборки.
- Первый build всё равно долгий: TDLib, WebRTC и TelegramCore компилируются с
  нуля.

## 8. Типовые ошибки

| Симптом | Причина и решение |
| --- | --- |
| `Base revision is ..., expected ...` | checkout не на закреплённом коммите. Выполните `git checkout 0d1bc5...`. |
| `Submodules are missing` | `git submodule update --init --recursive`. |
| `Xcode does not match` | скрипт обходит это через `--overrideXcodeVersion`; проверьте, что `xcodebuild -version` работает. |
| `unable to find utility "metal"` | установите Metal toolchain: `xcodebuild -downloadComponent MetalToolchain`, затем повторите сборку. |
| `requires Xcode ...` на GitHub | выбран раннер без нужного Xcode. Оставьте `xcode-27` или задайте `FEMBOYGRAM_RUNNER` с подходящим образом. |
| `rules_apple iOS rules revision` | изменился сабмодуль `rules_apple`. Верните закреплённую ревизию. |
| `Unexpected bundle identifier` | `APP_BUNDLE_ID` не совпадает с собранным. Проверьте конфигурацию. |
| `IPA is missing app extensions` | базовая сборка отключила расширения. Не передавайте флаги, отключающие extensions. |
| `Downloaded Bazel does not match` | повреждён кэш загрузки Bazel. Удалите `~/Library/Caches/Telegram/Bazel` и повторите. |
| `ccache not found` | `brew install ccache`; `.bazelrc` добавляет `/opt/homebrew/bin` в PATH. |
| `No space left on device` | освободите 40–60 ГБ; кэш Bazel может занимать десятки гигабайт. |
| Подпись не устанавливается | IPA всё ещё unsigned. Переподпишите его AltStore/Sideloadly/ESign. |

## 9. Проверка артефакта

```bash
python3 ci/verify_ipa.py \
  --ipa artifacts/Femboygram-unsigned.ipa \
  --bundle-id com.example.Femboygram \
  --version 13.2
```

Проверяются:

- целостность ZIP;
- ровно одно приложение в `Payload/`;
- `CFBundleIdentifier`, `CFBundleDisplayName = Femboygram`;
- платформа `iPhoneOS`, не симулятор;
- наличие `Assets.car` и ссылки на `AppIconLLC`;
- шесть обязательных расширений;
- отсутствие `embedded.mobileprovision`.

## 10. Обновление базового клиента

1. Измените `PINNED_COMMIT` в `scripts/apply_overlay.py` и
   `ci/femboygram_ci.py`, а также `ref` в workflow.
2. Запустите `python3 scripts/apply_overlay.py --source ...` на новом checkout.
3. Если якоря не совпали, обновите патчи и тесты.
4. Прогоните `python -m unittest discover -s tests -v`.
5. Соберите IPA и проверьте манифест.
