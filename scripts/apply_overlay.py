#!/usr/bin/env python3
"""Apply the Femboygram overlay to a clean AyuGram-iOS checkout.

The base repository is never vendored. This script copies the overlay tree and
then makes a small number of anchored, idempotent edits. Every anchor is checked
so a future upstream change fails loudly instead of silently producing a build
without Femboygram features.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import re
import shutil
import subprocess
import sys

PINNED_COMMIT = "0d1bc5b6392ff3eeae7ff66f198c8eca8bfeeea9"
ROOT = Path(__file__).resolve().parent.parent
OVERLAY = ROOT / "overlay"


class PatchError(RuntimeError):
    pass


def read_text(path: Path) -> tuple[str, str]:
    raw = path.read_bytes()
    text = raw.decode("utf-8")
    newline = "\r\n" if "\r\n" in text else "\n"
    return text.replace("\r\n", "\n"), newline


def write_text(path: Path, text: str, newline: str) -> None:
    if newline == "\r\n":
        text = text.replace("\n", "\r\n")
    path.write_bytes(text.encode("utf-8"))


def replace_once(text: str, old: str, new: str, label: str) -> str:
    if new and new in text:
        return text
    if text.count(old) != 1:
        raise PatchError(f"{label}: expected exactly one anchor, found {text.count(old)}")
    return text.replace(old, new, 1)


def replace_all(text: str, old: str, new: str) -> str:
    return text.replace(old, new)


def patch_file(path: Path, patch) -> None:
    text, newline = read_text(path)
    updated = patch(text)
    if updated == text:
        return
    write_text(path, updated, newline)


# ---------------------------------------------------------------------------
# Telegram/BUILD
# ---------------------------------------------------------------------------

def patch_telegram_build(text: str) -> str:
    # The upstream CI generates AyuClassic/AyuPurple/AyuRed icons at build time.
    # Femboygram skips that branding step, so those alternate sets do not exist.
    # A second application of the overlay must not fail on already-removed rows.
    anchors = [f'    "{name}",\n' for name in ("AyuClassic", "AyuPurple", "AyuRed")]
    present = [anchor for anchor in anchors if anchor in text]
    if present and len(present) != len(anchors):
        raise PatchError("alternate icon list is partially patched")
    for anchor in present:
        text = text.replace(anchor, "", 1)

    text = replace_once(
        text,
        'composer_icon_folders = ["AyuGram"]',
        "composer_icon_folders = []",
        "composer icon folders",
    )

    text = replace_once(
        text,
        '    app_icons = [ ":{}_icon".format(name) for name in composer_icon_folders ],',
        '    app_icons = [":DefaultAppIcon"],\n    primary_app_icon = "AppIconLLC",',
        "app icon assignment",
    )

    # Every Info.plist fragment in this file names the client. Replace only
    # display strings; target names and Bazel labels are case-sensitive and are
    # not touched by this spelling.
    text = replace_all(text, "AyuGram", "Femboygram")
    text = re.sub(r"(<string>[^<]*)Swiftgram([^<]*</string>)", r"\1Femboygram\2", text)
    return text


# ---------------------------------------------------------------------------
# Swiftgram/SGSettingsUI
# ---------------------------------------------------------------------------

def patch_settings_build(text: str) -> str:
    return replace_once(
        text,
        '        "//Swiftgram/SGSimpleSettings:SGSimpleSettings",\n',
        '        "//Swiftgram/SGSimpleSettings:SGSimpleSettings",\n'
        '        "//Swiftgram/Femboygram:Femboygram",\n',
        "SGSettingsUI dependency",
    )


def patch_settings_screen(text: str) -> str:
    text = replace_once(
        text,
        "import SGStrings\n",
        "import SGStrings\nimport Femboygram\n",
        "SGSettingsUI import",
    )

    text = replace_once(
        text,
        "    case history, appearance, update, checkUpdates, channel, developer, importChat, silentSending, sessionLog, buildInfo, reportScam, searchEngine, assistant, aiProvider, aiKey, aiModel, donate, aiLanguage, aiPersona, aiStyle, larpStars, larpTon, plugins, supporter, video, profileExtras\n",
        "    case history, appearance, update, checkUpdates, channel, developer, importChat, silentSending, sessionLog, buildInfo, reportScam, searchEngine, assistant, aiProvider, aiKey, aiModel, donate, aiLanguage, aiPersona, aiStyle, larpStars, larpTon, plugins, supporter, video, profileExtras, femboygram\n",
        "settings link enum",
    )

    text = replace_once(
        text,
        "    var presentController: ((ViewController) -> Void)?\n",
        "    var presentController: ((ViewController) -> Void)?\n"
        "    var presentFemboygramController: ((UIViewController) -> Void)?\n",
        "settings presentation closure",
    )

    text = replace_once(
        text,
        '    entries.append(.footer(id: 448, section: .assistant, text: s("Ayu.AIFooter")))\n',
        '    entries.append(.link(id: 453, section: .assistant, link: .femboygram, symbol: "wand.and.stars", tint: .pink, title: "Femboygram AI", label: FemboygramSettings.isAIEnabled ? "вкл" : "выкл"))\n'
        '    entries.append(.footer(id: 454, section: .assistant, text: s("Ayu.AIFooter")))\n',
        "Femboygram AI row",
    )

    text = replace_once(
        text,
        "        case .assistant:\n            pushController?(ayuGramAssistantController(context: context))\n",
        "        case .femboygram:\n            presentFemboygramController?(UINavigationController(rootViewController: femboygramSettingsController()))\n"
        "        case .assistant:\n            pushController?(ayuGramAssistantController(context: context))\n",
        "Femboygram AI action",
    )

    text = replace_once(
        text,
        '    presentController = { [weak controller] next in\n        controller?.present(next, in: .window(.root))\n    }\n',
        '    presentController = { [weak controller] next in\n        controller?.present(next, in: .window(.root))\n    }\n'
        '    presentFemboygramController = { [weak controller] next in\n        controller?.present(next, animated: true)\n    }\n',
        "Femboygram presentation assignment",
    )

    text = replace_once(
        text,
        'entries.append(.hero(id: 0, title: "AyuGram",',
        'entries.append(.hero(id: 0, title: "Femboygram",',
        "settings hero title",
    )
    text = replace_once(
        text,
        'title: .text("AyuGram")',
        'title: .text("Femboygram")',
        "settings navigation title",
    )
    return text


def patch_update_prompt(text: str) -> str:
    text = replace_once(
        text,
        "import SGStrings\n",
        "import SGStrings\nimport Femboygram\n",
        "update prompt import",
    )
    return replace_once(
        text,
        "    AyuGramPluginManager.shared.start(context: context)\n",
        "    AyuGramPluginManager.shared.start(context: context)\n"
        "    FemboygramRuntime.start()\n",
        "Femboygram runtime start",
    )


def patch_plugins(text: str) -> str:
    text = replace_once(
        text,
        "import SGStrings\n",
        "import SGStrings\nimport Femboygram\n",
        "plugins import",
    )
    return replace_once(
        text,
        '                    self.broadcast(name: "message.received", payload: ["peerId": String(message.id.peerId.toInt64()), "id": Int(message.id.id), "text": message.text, "date": Int(message.timestamp), "authorId": message.author.map { String($0.id.toInt64()) } ?? ""])\n',
        '                    self.broadcast(name: "message.received", payload: ["peerId": String(message.id.peerId.toInt64()), "id": Int(message.id.id), "text": message.text, "date": Int(message.timestamp), "authorId": message.author.map { String($0.id.toInt64()) } ?? ""])\n'
        '                    FemboygramPluginEngine.shared.handleIncoming(peerId: message.id.peerId.toInt64(), text: message.text, authorId: message.author?.id.toInt64())\n',
        "incoming plugin hook",
    )


# ---------------------------------------------------------------------------
# ChatTextInputPanelNode
# ---------------------------------------------------------------------------

def patch_composer_build(text: str) -> str:
    return replace_once(
        text,
        '        "//Swiftgram/SGSimpleSettings:SGSimpleSettings",\n',
        '        "//Swiftgram/SGSimpleSettings:SGSimpleSettings",\n'
        '        "//Swiftgram/Femboygram:Femboygram",\n',
        "composer dependency",
    )


def patch_composer_source(text: str) -> str:
    text = replace_once(
        text,
        "    public var isAIEnabled: Bool = false\n",
        "    public var isAIEnabled: Bool = false\n"
        "    \n"
        "    /// The chat this composer belongs to, used by Femboygram's per-chat AI role.\n"
        "    public var femboygramPeerId: Int64? {\n"
        "        return self.presentationInterfaceState?.renderedPeer?.peerId.toInt64()\n"
        "    }\n",
        "composer peer id",
    )

    text = replace_once(
        text,
        "        self.sendActionButtons.sendButtonLongPressed = { [weak self] node, gesture in\n"
        "            self?.interfaceInteraction?.displaySendMessageOptions(node, gesture)\n"
        "        }\n",
        "        self.sendActionButtons.sendButtonLongPressed = { [weak self] node, gesture in\n"
        "            guard let self else {\n"
        "                return\n"
        "            }\n"
        "            if FemboygramComposer.handleSendButtonLongPress(panel: self) {\n"
        "                return\n"
        "            }\n"
        "            self.interfaceInteraction?.displaySendMessageOptions(node, gesture)\n"
        "        }\n",
        "composer long press",
    )

    text = replace_once(
        text,
        "    @objc func sendButtonPressed() {\n",
        "    @objc func sendButtonPressed() {\n"
        "        if self.presentationInterfaceState?.interfaceState.mediaDraftState == nil,\n"
        "           self.presentationInterfaceState?.interfaceState.editMessage == nil,\n"
        "           FemboygramComposer.shouldIntercept(panel: self) {\n"
        "            FemboygramComposer.rewriteAndSend(panel: self)\n"
        "            return\n"
        "        }\n",
        "composer send interception",
    )
    return text


# ---------------------------------------------------------------------------
# Localisation
# ---------------------------------------------------------------------------

STRING_PAIR = re.compile(r'("(?:\\.|[^"\\])*")\s*=\s*("(?:\\.|[^"\\])*");')

# The base client ships a "verified official build" seal from AyuGram's update
# channel. Femboygram does not use that seal, so blindly renaming the strings
# would produce the false claim "official Femboygram build from
# @ayugramiosupdates". These overrides replace the security copy with honest
# wording. Russian and Ukrainian are translated because the base translates
# them; every other locale falls back to English.
STRING_OVERRIDES: dict[str, dict[str, str]] = {
    "en": {
        "Ayu.BuildInfoOfficial": "This is an unofficial Femboygram build. It is compiled from open source; only install builds from a source you trust.",
        "Ayu.BuildInfoModified": "This Femboygram build is not verified. It could have been modified by whoever compiled it. Only install builds from a source you trust, and never sign in with someone else's Apple ID.",
        "Ayu.BuildInfoUnknown": "This build could not be verified. That is normal for unofficial builds.",
        "Ayu.ScamText": "This copy of Femboygram may have been distributed by scammers, for example through someone else's Apple ID. Sign out of that Apple ID in iPhone Settings, delete this app and install Femboygram only from a source you trust.",
        "Ayu.BannedText": "Users reported that you scam people using Femboygram, so Femboygram is blocked on this device. If this is a mistake, contact whoever provided this build.",
        "Ayu.BannedTextReason": "Femboygram is blocked for your account. If this is a mistake, contact whoever provided this build.",
        "Ayu.ScamChannel": "AyuGram channel",
    },
    "ru": {
        "Ayu.BuildInfoOfficial": "Это неофициальная сборка Femboygram. Она собрана из открытого исходного кода; устанавливай только сборки из источника, которому доверяешь.",
        "Ayu.BuildInfoModified": "Эта сборка Femboygram не проверена: её мог изменить тот, кто её собрал. Устанавливай только сборки из источника, которому доверяешь, и никогда не входи в чужой Apple ID.",
        "Ayu.BuildInfoUnknown": "Сборку пока не удалось проверить. Для неофициальных сборок это нормально.",
        "Ayu.ScamText": "Эту копию Femboygram могли распространять мошенники, например через чужой Apple ID. Выйди из чужого Apple ID в настройках iPhone, удали это приложение и устанавливай Femboygram только из источника, которому доверяешь.",
        "Ayu.BannedText": "На тебя пожаловались, что ты обманываешь людей с помощью Femboygram, поэтому Femboygram на этом устройстве заблокирован. Если это ошибка, обратись к тому, у кого ты получил сборку.",
        "Ayu.BannedTextReason": "Femboygram для твоего аккаунта заблокирован. Если это ошибка, обратись к тому, у кого ты получил сборку.",
        "Ayu.ScamChannel": "Канал AyuGram",
    },
    "uk": {
        "Ayu.BuildInfoOfficial": "Це неофіційна збірка Femboygram. Вона зібрана з відкритого вихідного коду; встановлюй лише збірки з джерела, якому довіряєш.",
        "Ayu.BuildInfoModified": "Ця збірка Femboygram не перевірена: її міг змінити той, хто її збирав. Встановлюй лише збірки з джерела, якому довіряєш, і ніколи не входь у чужий Apple ID.",
        "Ayu.BuildInfoUnknown": "Збірку поки не вдалося перевірити. Для неофіційних збірок це нормально.",
        "Ayu.ScamText": "Цю копію Femboygram могли поширювати шахраї, наприклад через чужий Apple ID. Вийди з чужого Apple ID у налаштуваннях iPhone, видали цю програму й встановлюй Femboygram лише з джерела, якому довіряєш.",
        "Ayu.BannedText": "На тебе поскаржилися, що ти обманюєш людей за допомогою Femboygram, тому Femboygram на цьому пристрої заблоковано. Якщо це помилка, звернися до того, у кого ти отримав збірку.",
        "Ayu.BannedTextReason": "Femboygram для твого акаунта заблоковано. Якщо це помилка, звернися до того, у кого ти отримав збірку.",
        "Ayu.ScamChannel": "Канал AyuGram",
    },
}


def override_string(text: str, key: str, value: str) -> str:
    pattern = re.compile(r'("' + re.escape(key) + r'"\s*=\s*)"(?:\\.|[^"\\])*";')
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return pattern.sub(lambda match: match.group(1) + '"' + escaped + '";', text)


def patch_strings(text: str, locale: str = "en") -> str:
    text = text.replace("// AyuGram", "// Femboygram")
    text = text.replace("// Swiftgram", "// Femboygram")

    def repl(match: re.Match) -> str:
        value = match.group(2)
        updated = value.replace("AyuGram", "Femboygram").replace("Swiftgram", "Femboygram")
        if updated == value:
            return match.group(0)
        start, end = match.span(2)
        base = match.start()
        return match.group(0)[: start - base] + updated + match.group(0)[end - base :]

    text = STRING_PAIR.sub(repl, text)
    for key, value in STRING_OVERRIDES.get(locale, STRING_OVERRIDES["en"]).items():
        text = override_string(text, key, value)
    return text


# ---------------------------------------------------------------------------
# Driver
# ---------------------------------------------------------------------------

def copy_overlay(source: Path) -> None:
    if not OVERLAY.is_dir():
        raise PatchError(f"overlay directory is missing: {OVERLAY}")
    shutil.copytree(OVERLAY, source, dirs_exist_ok=True)
    # The base ships a single 1024 px `Swiftgram.png` referenced by the old
    # catalog. The overlay replaces Contents.json with the full iPhone/iPad
    # matrix; leaving the old file behind makes actool warn about an
    # unassigned child.
    (source / "Telegram" / "Telegram-iOS" / "DefaultAppIcon.xcassets" / "AppIconLLC.appiconset" / "Swiftgram.png").unlink(missing_ok=True)


def git_head(source: Path) -> str | None:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=source, text=True, stderr=subprocess.DEVNULL
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def apply(source: Path, allow_other_revision: bool = False) -> None:
    source = source.resolve()
    if not (source / "Telegram" / "BUILD").is_file():
        raise PatchError(f"not an AyuGram-iOS checkout: {source}")

    head = git_head(source)
    if head and head != PINNED_COMMIT and not allow_other_revision:
        raise PatchError(
            f"base revision is {head}, expected {PINNED_COMMIT}; "
            "pass --allow-other-revision only for a deliberate upstream bump"
        )

    copy_overlay(source)

    patch_file(source / "Telegram" / "BUILD", patch_telegram_build)
    patch_file(source / "Swiftgram" / "SGSettingsUI" / "BUILD", patch_settings_build)
    patch_file(source / "Swiftgram" / "SGSettingsUI" / "Sources" / "AyuGramSettingsScreen.swift", patch_settings_screen)
    patch_file(source / "Swiftgram" / "SGSettingsUI" / "Sources" / "AyuGramUpdatePrompt.swift", patch_update_prompt)
    patch_file(source / "Swiftgram" / "SGSettingsUI" / "Sources" / "AyuGramPlugins.swift", patch_plugins)
    patch_file(
        source / "submodules" / "TelegramUI" / "Components" / "Chat" / "ChatTextInputPanelNode" / "BUILD",
        patch_composer_build,
    )
    patch_file(
        source / "submodules" / "TelegramUI" / "Components" / "Chat" / "ChatTextInputPanelNode" / "Sources" / "ChatTextInputPanelNode.swift",
        patch_composer_source,
    )

    string_files = []
    string_files.extend((source / "Telegram" / "Telegram-iOS").glob("*.lproj/Localizable.strings"))
    string_files.extend((source / "Telegram" / "Telegram-iOS").glob("*.lproj/InfoPlist.strings"))
    string_files.extend((source / "Swiftgram" / "SGStrings" / "Strings").glob("*.lproj/SGLocalizable.strings"))
    for path in sorted(string_files):
        locale = path.parent.name.split(".")[0]
        patch_file(path, lambda text, locale=locale: patch_strings(text, locale))

    print(f"Femboygram overlay applied to {source}")
    print(f"  base revision: {head or 'not a git checkout'}")
    print(f"  localisation files patched: {len(string_files)}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True, help="clean AyuGram-iOS checkout")
    parser.add_argument("--allow-other-revision", action="store_true")
    args = parser.parse_args()
    try:
        apply(args.source, args.allow_other_revision)
    except PatchError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
