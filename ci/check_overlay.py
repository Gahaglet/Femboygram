#!/usr/bin/env python3
"""Validate the Femboygram overlay before an expensive Bazel build.

Two modes are supported:

* ``--root`` only: check the overlay repository itself (files, BUILD labels,
  icon dimensions, required feature strings).
* ``--root`` and ``--source``: additionally check the base checkout anchors and,
  when the overlay has already been applied, the resulting branded files.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import struct
import sys

REQUIRED_SOURCES = [
    "FemboygramAIService.swift",
    "VisualSpoofManager.swift",
    "PluginEngine.swift",
    "FemboygramSettingsController.swift",
    "FemboygramCreditsController.swift",
    "FemboygramSettings.swift",
    "FemboygramChatBridge.swift",
    "FemboygramRuntime.swift",
]

ALTERNATE_ICONS = [
    "BlueIcon",
    "New2",
    "New1",
    "BlackIcon",
    "BlueClassicIcon",
    "BlackClassicIcon",
    "BlueFilledIcon",
    "BlackFilledIcon",
    "WhiteFilledIcon",
    "Premium",
    "PremiumBlack",
    "PremiumTurbo",
    "SGDefault",
    "SGBlack",
    "SGLegacy",
    "SGInverted",
    "SGWhite",
    "SGNight",
    "SGSky",
    "SGTitanium",
    "SGNeon",
    "SGNeonBlue",
    "SGGlass",
    "SGSparkling",
    "SGBeta",
    "SGPro",
    "SGGold",
    "SGDucky",
    "SGDay",
]


class CheckError(RuntimeError):
    pass


def png_size(path: Path) -> tuple[int, int]:
    data = path.read_bytes()
    if len(data) < 24 or data[:8] != b"\x89PNG\r\n\x1a\n":
        raise CheckError("Not a PNG: " + str(path))
    width, height = struct.unpack(">II", data[16:24])
    return width, height


def require_file(path: Path):
    if not path.is_file():
        raise CheckError("Missing file: " + str(path))


def require_text(path: Path, needle: str, label: str):
    require_file(path)
    if needle not in path.read_text(encoding="utf-8"):
        raise CheckError(label + ": missing " + needle + " in " + str(path))


def require_absent(path: Path, needle: str, label: str):
    require_file(path)
    if needle in path.read_text(encoding="utf-8"):
        raise CheckError(label + ": still contains " + needle + " in " + str(path))


def read_strings_text(path: Path) -> str:
    """Decode a .strings file, including legacy UTF-16 and single-byte files.

    Some older localisations in the base tree are not UTF-8. The branding
    audit only needs to see ASCII brand names, so a lossless single-byte
    fallback is safe and keeps the check from crashing on unrelated files.
    """
    data = path.read_bytes()
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16")
    if data.startswith(b"\xef\xbb\xbf"):
        return data.decode("utf-8-sig")
    # UTF-16LE text made only of ASCII characters is also valid UTF-8, so
    # NUL bytes have to be handled before the UTF-8 attempt.
    if b"\x00" in data:
        best: tuple[int, str] | None = None
        for encoding in ("utf-16-le", "utf-16-be"):
            try:
                candidate = data.decode(encoding)
            except UnicodeError:
                continue
            score = sum(
                1
                for character in candidate
                if character.isascii() and (character.isprintable() or character in "\r\n\t")
            )
            if best is None or score > best[0]:
                best = (score, candidate)
        if best is not None and best[0] > 0:
            return best[1]
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        pass
    return data.decode("latin-1")


def check_icon_catalogue(root: Path):
    assets = root / "overlay/Telegram/Telegram-iOS/DefaultAppIcon.xcassets"
    appiconset = assets / "AppIconLLC.appiconset"
    contents_path = appiconset / "Contents.json"
    require_file(contents_path)
    try:
        contents = json.loads(contents_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise CheckError("Invalid app icon Contents.json: " + str(error)) from error
    images = contents.get("images")
    if not isinstance(images, list) or not images:
        raise CheckError("App icon catalogue is empty")
    seen_marketing = False
    for entry in images:
        filename = entry.get("filename")
        size = entry.get("size", "")
        scale = entry.get("scale", "1x")
        if not filename or "x" not in size:
            raise CheckError("Malformed app icon entry: " + str(entry))
        path = appiconset / filename
        require_file(path)
        points = float(size.split("x", 1)[0])
        factor = int(scale.rstrip("x"))
        expected = int(round(points * factor))
        actual = png_size(path)
        if actual != (expected, expected):
            raise CheckError(
                filename + " is " + str(actual) + ", expected " + str((expected, expected))
            )
        if entry.get("idiom") == "ios-marketing":
            if expected != 1024:
                raise CheckError("Marketing icon must be 1024x1024")
            seen_marketing = True
    if not seen_marketing:
        raise CheckError("App icon catalogue has no 1024x1024 marketing icon")
    if png_size(root / "icon.png") != (1024, 1024):
        raise CheckError("icon.png must be 1024x1024")

    composer = root / "overlay/Telegram/Telegram-iOS/Swiftgram.icon"
    require_file(composer / "icon.json")
    require_file(composer / "Assets/Femboygram.png")
    if png_size(composer / "Assets/Femboygram.png") != (1024, 1024):
        raise CheckError("Swiftgram.icon asset must be 1024x1024")

    for name in ALTERNATE_ICONS:
        folder = root / "overlay/Telegram/Telegram-iOS" / (name + ".alticon")
        for scale, size in (("2x", 120), ("3x", 180)):
            image = folder / (name + "@" + scale + ".png")
            require_file(image)
            if png_size(image) != (size, size):
                raise CheckError(name + " alternate icon @" + scale + " must be " + str(size))
    for removed in ("AyuClassic", "AyuPurple", "AyuRed"):
        if (root / "overlay/Telegram/Telegram-iOS" / (removed + ".alticon")).exists():
            raise CheckError("Removed alternate icon is still present: " + removed)


def check_brand_assets(root: Path):
    """Every in-app brand image must be replaced by a Femboygram asset."""
    settings_root = root / "overlay/Swiftgram/SGSettingsUI/Images.xcassets"

    def check_png_set(folder: Path, expected: dict[str, int]):
        require_file(folder / "Contents.json")
        try:
            contents = json.loads((folder / "Contents.json").read_text(encoding="utf-8"))
        except json.JSONDecodeError as error:
            raise CheckError("Invalid asset Contents.json in " + str(folder) + ": " + str(error)) from error
        filenames = {
            entry.get("filename")
            for entry in contents.get("images", [])
            if entry.get("filename")
        }
        for filename, size in expected.items():
            if filename not in filenames:
                raise CheckError("Asset catalogue does not reference " + filename)
            path = folder / filename
            require_file(path)
            if png_size(path) != (size, size):
                raise CheckError(str(path) + " must be " + str((size, size)))

    check_png_set(
        settings_root / "FemboygramSettings.imageset",
        {"FemboygramSettings@2x.png": 58, "FemboygramSettings@3x.png": 87},
    )
    for name in ("SwiftgramSettings", "SwiftgramPro"):
        check_png_set(
            settings_root / (name + ".imageset"),
            {"Femboygram@2x.png": 58, "Femboygram@3x.png": 87},
        )
    check_png_set(
        settings_root / "SwiftgramContextMenu.imageset",
        {"FemboygramContextMenu@2x.png": 58, "FemboygramContextMenu@3x.png": 87},
    )
    for scale, size in (("2x", 58), ("3x", 87)):
        path = settings_root / "AyuUpdatesChannel.imageset" / ("AyuUpdatesChannel@" + scale + ".png")
        require_file(path)
        if png_size(path) != (size, size):
            raise CheckError("Channel icon @" + scale + " must be " + str(size))

    for relative in (
        "overlay/Telegram/Watch/App/Assets.xcassets/AppIcon.appiconset/Swiftgram.png",
        "overlay/Telegram/WatchApp/tgwatch Watch App/Assets.xcassets/AppIcon.appiconset/Swiftgram.png",
    ):
        path = root / relative
        require_file(path)
        if png_size(path) != (1024, 1024):
            raise CheckError("Watch icon must be 1024x1024: " + relative)


def check_overlay_sources(root: Path):
    sources = root / "overlay/Swiftgram/Femboygram/Sources"
    for name in REQUIRED_SOURCES:
        require_file(sources / name)

    require_text(sources / "FemboygramSettings.swift", "https://api.deepseek.com/chat/completions", "DeepSeek endpoint")
    for model in ("deepseek-flash", "deepseek-v4-pro", "deepseek-chat", "deepseek-reasoner"):
        require_text(sources / "FemboygramSettings.swift", model, "DeepSeek model preset")
    require_text(sources / "PluginEngine.swift", "onOutgoingMessage", "plugin outgoing hook")
    require_text(sources / "PluginEngine.swift", "onIncomingMessage", "plugin incoming hook")
    require_text(sources / "VisualSpoofManager.swift", "AyuGramLarpBalance.stars", "Stars balance bridge")
    require_text(sources / "VisualSpoofManager.swift", "AyuGramLarpBalance.tonNano", "TON balance bridge")
    require_text(sources / "FemboygramSettingsController.swift", "Femboygram", "settings controller")
    controller = sources / "FemboygramSettingsController.swift"
    if "FemboygramHeaderView" in controller.read_text(encoding="utf-8"):
        raise CheckError("Femboygram settings still has the top banner")
    credits = sources / "FemboygramCreditsController.swift"
    for credit in ("DeepSeek V4.1 Flash", "Gahaglet", "Elvix"):
        require_text(credits, credit, "Credits entry")
    require_text(
        root
        / "overlay/submodules/TelegramUI/Components/Chat/ChatTextInputPanelNode/Sources/FemboygramComposer.swift",
        "/tldr",
        "Chat TL;DR",
    )

    build = root / "overlay/Swiftgram/Femboygram/BUILD"
    require_text(build, 'name = "Femboygram"', "module target")
    require_text(build, "SGSimpleSettings", "module dependency")


def check_config_template(root: Path):
    template = root / "build-system/template_minimal_development_configuration.json"
    require_file(template)
    try:
        data = json.loads(template.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise CheckError("Invalid configuration template: " + str(error)) from error
    for key in ("bundle_id", "api_id", "api_hash", "team_id", "is_internal_build", "is_appstore_build"):
        if key not in data:
            raise CheckError("Configuration template is missing " + key)
    if data.get("is_internal_build") not in (True, "true"):
        raise CheckError("Configuration template must be an internal build")
    if data.get("is_appstore_build") not in (False, "false"):
        raise CheckError("Configuration template must not be an App Store build")


def check_base_anchors(source: Path):
    telegram = source / "Telegram/BUILD"
    require_file(telegram)
    text = telegram.read_text(encoding="utf-8")
    applied = "app_icons = [\":DefaultAppIcon\"]" in text
    if applied:
        if 'primary_app_icon = "AppIconLLC"' not in text:
            raise CheckError("Applied Telegram/BUILD is missing primary_app_icon")
        if "composer_icon_folders = []" not in text:
            raise CheckError("Applied Telegram/BUILD still has composer icons")
        if "<string>AyuGram</string>" in text:
            raise CheckError("Applied Telegram/BUILD still has AyuGram display strings")
    else:
        for anchor in (
            'composer_icon_folders = ["AyuGram"]',
            'app_icons = [ ":{}_icon".format(name) for name in composer_icon_folders ],',
            "<string>AyuGram</string>",
        ):
            if anchor not in text:
                raise CheckError("Telegram/BUILD anchor changed: " + anchor)

    settings = source / "Swiftgram/SGSettingsUI/Sources/AyuGramSettingsScreen.swift"
    require_file(settings)
    settings_text = settings.read_text(encoding="utf-8")
    if "import Femboygram" in settings_text:
        if "presentFemboygramController" not in settings_text:
            raise CheckError("Applied settings screen has no Femboygram presentation closure")
    else:
        for anchor in ("var presentController: ((ViewController) -> Void)?", "case .assistant:"):
            if anchor not in settings_text:
                raise CheckError("Settings screen anchor changed: " + anchor)

    composer = (
        source
        / "submodules/TelegramUI/Components/Chat/ChatTextInputPanelNode/Sources/ChatTextInputPanelNode.swift"
    )
    require_file(composer)
    composer_text = composer.read_text(encoding="utf-8")
    if "FemboygramComposer" in composer_text:
        for anchor in ("femboygramPeerId", "FemboygramComposer.shouldIntercept"):
            if anchor not in composer_text:
                raise CheckError("Applied composer is missing " + anchor)
        require_file(composer.parent / "FemboygramComposer.swift")
    elif "    @objc func sendButtonPressed() {" not in composer_text:
        raise CheckError("Composer sendButtonPressed anchor changed")

    composer_build = composer.parent.parent / "BUILD"
    require_file(composer_build)
    if "FemboygramComposer" in composer_text and (
        "//Swiftgram/Femboygram:Femboygram" not in composer_build.read_text(encoding="utf-8")
    ):
        raise CheckError("Applied composer BUILD has no Femboygram dependency")

    if not applied:
        for relative, anchor in (
            ("Swiftgram/SGSimpleSettings/Sources/AyuGramUpdates.swift", 'public static let channelURL = "https://t.me/ayugramiosupdates"'),
            ("Swiftgram/SGSettingsUI/Sources/AyuGramUpdatePrompt.swift", "AyuGramUpdates.developerId"),
        ):
            path = source / relative
            require_file(path)
            if anchor not in path.read_text(encoding="utf-8"):
                raise CheckError("Base anchor changed: " + relative)

    if applied:
        # The base security screen advertises AyuGram's update channel. Blind
        # branding would turn that into "official Femboygram build from
        # @ayugramiosupdates", so the overlay replaces the copy. Keep it that
        # way even after a future string edit.
        for strings in (source / "Swiftgram/SGStrings/Strings").glob("*.lproj/SGLocalizable.strings"):
            text = strings.read_text(encoding="utf-8")
            if "@ayugramiosupdates" in text:
                raise CheckError("Localisation still points at the AyuGram channel: " + strings.name)
            if "is the official Femboygram build" in text:
                raise CheckError("Localisation claims an official Femboygram build: " + strings.name)
        settings_text = settings.read_text(encoding="utf-8")
        for needle in (".hero(id: 0,", "section: .donate", "link: .donate"):
            if needle in settings_text:
                raise CheckError("Applied settings screen still contains " + needle)
        check_applied_branding(source)


def check_applied_branding(source: Path):
    peer_info = source / "submodules/TelegramUI/Components/PeerInfo/PeerInfoScreen/Sources/PeerInfoSettingsItems.swift"
    require_text(
        peer_info,
        'items[.swiftgram]!.append(PeerInfoScreenDisclosureItem(id: 0, text: "Femboygram"',
        "Peer Info Femboygram row",
    )
    for needle in ('text: "Swiftgram Pro"', 'text: "Swiftgram"', 'text: "AyuGram"'):
        require_absent(peer_info, needle, "Peer Info legacy plate")

    context_menu = source / "submodules/TelegramUI/Sources/ChatInterfaceStateContextMenus.swift"
    require_text(context_menu, 'text: "Femboygram"', "chat context menu brand")
    require_absent(context_menu, 'text: "Swiftgram"', "chat context menu legacy brand")

    settings = source / "Swiftgram/SGSettingsUI/Sources/AyuGramSettingsScreen.swift"
    require_text(settings, 's("Ayu.InterfaceSettings")', "Interface settings row")
    require_text(settings, "case .interface:", "Interface settings action")
    require_text(
        settings,
        "pushController?(sgSettingsController(context: context))",
        "Interface settings controller",
    )
    for needle in (".hero(id: 0,", "section: .donate", "link: .donate"):
        require_absent(settings, needle, "removed settings section")

    updates = source / "Swiftgram/SGSimpleSettings/Sources/AyuGramUpdates.swift"
    require_text(updates, 'https://t.me/femboygram149', "Femboygram updates channel")
    require_text(updates, "Gahaglet/Femboygram", "Femboygram update manifest")
    require_absent(updates, "ayugramiosupdates", "legacy updates channel")
    require_absent(updates, "mapix3/AyuGram-iOS", "legacy update manifest")

    prompt = source / "Swiftgram/SGSettingsUI/Sources/AyuGramUpdatePrompt.swift"
    require_text(prompt, "https://t.me/Maimai_Ogsell", "developer contact")
    require_absent(prompt, "AyuGramUpdates.developerId", "legacy developer lookup")

    badge = source / "submodules/Display/Source/AyuGramAppBadge.swift"
    require_text(badge, '"FemboygramSettings"', "app icon in settings")
    require_text(badge, "plainStyle", "drawn-only app badges")
    require_absent(badge, "ayuGramBundleImageLoader?(String(style.dropFirst", "Swiftgram bitmap badge loader")
    require_absent(badge, '("SG:Components/AppBadge"', "Swiftgram bitmap badge styles")

    controller = source / "Swiftgram/Femboygram/Sources/FemboygramSettingsController.swift"
    require_text(controller, "FemboygramCreditsController", "Credits screen link")
    credits = source / "Swiftgram/Femboygram/Sources/FemboygramCreditsController.swift"
    for credit in ("DeepSeek V4.1 Flash", "Gahaglet", "Elvix"):
        require_text(credits, credit, "Credits entry")
    require_absent(controller, "FemboygramHeaderView", "settings top banner")

    localization = source / "Swiftgram/SGStrings/Sources/LocalizationManager.swift"
    require_text(
        localization,
        '.replacingOccurrences(of: "AyuGram", with: "Femboygram")',
        "AyuGram runtime sanitizer",
    )
    require_text(
        localization,
        '.replacingOccurrences(of: "Swiftgram", with: "Femboygram")',
        "Swiftgram runtime sanitizer",
    )
    require_text(
        localization,
        "// Femboygram: bundled strings are already rebranded; never fetch",
        "disabled upstream localisations",
    )

    sg_english = source / "Swiftgram/SGStrings/Strings/en.lproj/SGLocalizable.strings"
    require_text(sg_english, '"Ayu.InterfaceSettings" = "Interface";', "Interface settings label")
    require_text(sg_english, '"Ayu.SessionLog" = "Femboygram log";', "rebranded session log")

    telegram_english = source / "Telegram/Telegram-iOS/en.lproj/Localizable.strings"
    require_text(
        telegram_english,
        '"Conversation.UpdateTelegram" = "UPDATE FEMBOYGRAM";',
        "rebranded update banner",
    )
    require_text(
        telegram_english,
        '"Notifications.TelegramTones" = "FEMBOYGRAM TONES";',
        "rebranded notification tones",
    )

    intents = source / "Telegram/Telegram-iOS/en.lproj/AppIntentVocabulary.plist"
    require_text(intents, "Femboygram", "Siri example phrase")
    for needle in ("Swiftgram", "AyuGram"):
        require_absent(intents, needle, "Siri example brand")

    watch_info = source / "Telegram/WatchApp/tgwatch Watch App/Info.plist"
    require_text(watch_info, "<string>Femboygram</string>", "Watch display name")
    require_absent(watch_info, "Swiftgram", "Watch legacy display name")

    storyboard = source / "Telegram/Watch/App/Base.lproj/Interface.storyboard"
    require_text(storyboard, 'title="Femboygram"', "Watch storyboard title")
    require_absent(storyboard, 'title="Swiftgram"', "Watch legacy storyboard title")

    controller = source / "Swiftgram/Femboygram/Sources/FemboygramSettingsController.swift"
    for needle in ("AyuGram/Swiftgram", "AyuGram / Swiftgram", '"Основа"'):
        require_absent(controller, needle, "in-app about copy")

    pair = re.compile(r'"((?:\\.|[^"\\])*)"\s*=\s*"((?:\\.|[^"\\])*)"\s*;')
    brand = re.compile(r"ayugram|swiftgram", re.I)
    paywall_url = re.compile(r"https://swiftgram\.app/[^\s\"\\]*")
    # Only app-owned localisations are user-visible. Third-party SDKs and
    # helper tools also ship .strings files, some in legacy encodings.
    for strings_root in (source / "Telegram", source / "Swiftgram"):
        for strings in sorted(strings_root.rglob("*.strings")):
            text = read_strings_text(strings)
            for match in pair.finditer(text):
                value = match.group(2)
                if not brand.search(value) or paywall_url.fullmatch(value):
                    continue
                raise CheckError(
                    "Localisation value still shows a legacy brand: "
                    + str(strings)
                    + " :: "
                    + match.group(1)
                )


def check_overlay(root: Path, source: Path | None = None):
    root = Path(root)
    require_file(root / "scripts/apply_overlay.py")
    require_file(root / "scripts/generate_app_icons.py")
    require_file(root / "LICENSE")
    check_overlay_sources(root)
    check_icon_catalogue(root)
    check_brand_assets(root)
    check_config_template(root)
    if source is not None:
        check_base_anchors(Path(source))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent)
    parser.add_argument("--source", type=Path, default=None)
    args = parser.parse_args()
    try:
        check_overlay(args.root, args.source)
    except CheckError as error:
        print("error: " + str(error), file=sys.stderr)
        return 1
    print("Femboygram overlay checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
