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


def replace_function_once(text: str, signature: str, replacement: str, label: str) -> str:
    """Replace a top-level Swift function, tolerating an already-patched tree."""
    if replacement in text:
        return text
    pattern = re.compile(r"(?ms)^" + re.escape(signature) + r".*?^\}\n")
    matches = pattern.findall(text)
    if len(matches) != 1:
        raise PatchError(f"{label}: expected exactly one function, found {len(matches)}")
    return text.replace(matches[0], replacement, 1)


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
        "    case history, appearance, update, checkUpdates, channel, developer, importChat, silentSending, sessionLog, buildInfo, reportScam, searchEngine, assistant, aiProvider, aiKey, aiModel, donate, aiLanguage, aiPersona, aiStyle, larpStars, larpTon, plugins, supporter, video, profileExtras, femboygram, interface\n",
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
        '    entries.append(.link(id: 617, section: .client, link: .profileExtras, symbol: "person.crop.circle.badge.plus", tint: .blue, title: s("Ayu.ProfileExtras.Title"), label: ""))\n',
        '    entries.append(.link(id: 617, section: .client, link: .profileExtras, symbol: "person.crop.circle.badge.plus", tint: .blue, title: s("Ayu.ProfileExtras.Title"), label: ""))\n'
        '    entries.append(.link(id: 618, section: .client, link: .interface, symbol: "slider.horizontal.3", tint: .gray, title: s("Ayu.InterfaceSettings"), label: ""))\n',
        "interface settings row",
    )

    text = replace_once(
        text,
        "        case .assistant:\n            pushController?(ayuGramAssistantController(context: context))\n",
        "        case .femboygram:\n            presentFemboygramController?(UINavigationController(rootViewController: femboygramSettingsController()))\n"
        "        case .interface:\n            pushController?(sgSettingsController(context: context))\n"
        "        case .assistant:\n            pushController?(ayuGramAssistantController(context: context))\n",
        "Femboygram AI and interface actions",
    )

    text = replace_once(
        text,
        '    presentController = { [weak controller] next in\n        controller?.present(next, in: .window(.root))\n    }\n',
        '    presentController = { [weak controller] next in\n        controller?.present(next, in: .window(.root))\n    }\n'
        '    presentFemboygramController = { [weak controller] next in\n        controller?.present(next, animated: true)\n    }\n',
        "Femboygram presentation assignment",
    )

    text = patch_settings_layout(text)
    return text


def patch_settings_layout(text: str) -> str:
    """Drop the summary card and the donation section, then brand the title."""
    hero = re.compile(
        r'(?m)^    entries\.append\(\.hero\(id: 0, title: "(?:AyuGram|Femboygram)",[^\n]*\n'
    )
    if hero.search(text):
        text = hero.sub("", text, count=1)
    elif ".hero(id: 0," in text:
        raise PatchError("settings hero anchor changed")

    donate = (
        '    entries.append(.header(id: 800, section: .donate, text: s("Ayu.DonateSection")))\n'
        '    entries.append(.link(id: 810, section: .donate, link: .donate, symbol: "heart.fill", tint: .pink, title: s("Ayu.Donate"), label: ""))\n'
        '    entries.append(.footer(id: 820, section: .donate, text: s("Ayu.DonateFooter")))\n'
    )
    if donate in text:
        text = text.replace(donate, "", 1)
    elif "section: .donate" in text:
        raise PatchError("settings donate anchor changed")

    return replace_once(
        text,
        'title: .text("AyuGram")',
        'title: .text("Femboygram")',
        "settings navigation title",
    )


def patch_update_prompt(text: str) -> str:
    text = replace_once(
        text,
        "import SGStrings\n",
        "import SGStrings\nimport Femboygram\n",
        "update prompt import",
    )
    text = replace_once(
        text,
        "    AyuGramPluginManager.shared.start(context: context)\n",
        "    AyuGramPluginManager.shared.start(context: context)\n"
        "    FemboygramRuntime.start()\n",
        "Femboygram runtime start",
    )
    return patch_developer_contact(text)


def patch_developer_contact(text: str) -> str:
    old_developer = (
        "func ayuGramOpenDeveloper(context: AccountContext) {\n"
        "    let peerId = EnginePeer.Id(AyuGramUpdates.developerId)\n"
        "    let _ = (context.engine.data.get(TelegramEngine.EngineData.Item.Peer.Peer(id: peerId)) |> deliverOnMainQueue).startStandalone(next: { peer in\n"
        "        if let peer, let profile = context.sharedContext.makePeerInfoController(context: context, updatedPresentationData: nil, peer: peer, mode: .generic, avatarInitiallyExpanded: false, fromChat: false, requestsContext: nil) {\n"
        "            (context.sharedContext.mainWindow?.viewController as? NavigationController)?.pushViewController(profile)\n"
        "        } else {\n"
        '            ayuGramOpenLink(context: context, url: "https://t.me/@id\\(AyuGramUpdates.developerId)")\n'
        "        }\n"
        "    })\n"
        "}\n"
    )
    new_developer = (
        "func ayuGramOpenDeveloper(context: AccountContext) {\n"
        '    ayuGramOpenLink(context: context, url: "https://t.me/Maimai_Ogsell")\n'
        "}\n"
    )
    return replace_brand(text, old_developer, new_developer, "developer contact link")


def patch_updates(text: str) -> str:
    """Point the update checker at Femboygram and use the new public channel."""
    text = replace_brand(
        text,
        'public static let manifestURL = URL(string: "https://raw.githubusercontent.com/mapix3/AyuGram-iOS/standard/update.json")!',
        'public static let manifestURL = URL(string: "https://raw.githubusercontent.com/Gahaglet/Femboygram/main/update.json")!',
        "update manifest URL",
    )
    return replace_brand(
        text,
        'public static let channelURL = "https://t.me/ayugramiosupdates"',
        'public static let channelURL = "https://t.me/femboygram149"',
        "updates channel URL",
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
# User-visible branding outside the localisation tables
# ---------------------------------------------------------------------------

def replace_brand(text: str, old: str, new: str, label: str) -> str:
    """Replace a user-visible literal, tolerating an already-patched file."""
    if old in text:
        return text.replace(old, new)
    if new in text:
        return text
    raise PatchError(f"{label}: expected {old!r} or {new!r}")


def patch_peer_info_settings(text: str) -> str:
    old = (
        "    // let locale = presentationData.strings.baseLanguageCode\n"
        "    // MARK: Swiftgram\n"
        "    let hasNewSGFeatures = {\n"
        "        return false\n"
        "    }\n"
        "    let swiftgramLabel: PeerInfoScreenDisclosureItem.Label\n"
        "    if hasNewSGFeatures() {\n"
        "        swiftgramLabel = .titleBadge(presentationData.strings.Settings_New, presentationData.theme.list.itemAccentColor)\n"
        "    } else {\n"
        "        swiftgramLabel = .none\n"
        "    }\n"
        "\n"
        "    let sgWebSettings = context.currentAppConfiguration.with({ $0 }).sgWebSettings\n"
        "    items[.swiftgram]!.append(PeerInfoScreenDisclosureItem(id: 0, text: \"Swiftgram Pro\", icon: PresentationResourcesSettings.swiftgramPro, action: {\n"
        "        interaction.openSettings(.swiftgramPro)\n"
        "    }))\n"
        "    items[.swiftgram]!.append(PeerInfoScreenDisclosureItem(id: 1, label: swiftgramLabel, text: \"Swiftgram\", icon: PresentationResourcesSettings.swiftgram, action: {\n"
        "        interaction.openSettings(.swiftgram)\n"
        "    }))\n"
        "\n"
        "    items[.swiftgram]!.append(PeerInfoScreenDisclosureItem(id: 2, text: \"AyuGram\", icon: ayuGramSettingsIcon(), action: {\n"
        "        interaction.openSettings(.ayuGramPrivacy)\n"
        "    }))\n"
    )
    new = (
        "    let sgWebSettings = context.currentAppConfiguration.with({ $0 }).sgWebSettings\n"
        "\n"
        "    // MARK: Femboygram\n"
        "    // One top-level entry for every Femboygram setting. The old Swiftgram,\n"
        "    // Swiftgram Pro and AyuGram rows are merged into this single plate.\n"
        "    items[.swiftgram]!.append(PeerInfoScreenDisclosureItem(id: 0, text: \"Femboygram\", icon: ayuGramSettingsIcon(), action: {\n"
        "        interaction.openSettings(.ayuGramPrivacy)\n"
        "    }))\n"
    )
    return replace_brand(text, old, new, "peer info settings")


def patch_chat_context_menu(text: str) -> str:
    return replace_brand(
        text,
        'text: "Swiftgram"',
        'text: "Femboygram"',
        "chat context menu",
    )


def patch_restriction_text(text: str) -> str:
    return replace_brand(
        text,
        '"Unavailable in Swiftgram due to App Store Guidelines"',
        '"Unavailable in Femboygram due to App Store Guidelines"',
        "restriction text",
    )


def patch_telegram_to_femboygram(text: str) -> str:
    return replace_brand(
        text,
        '.replacingOccurrences(of: "Telegram", with: "Swiftgram")',
        '.replacingOccurrences(of: "Telegram", with: "Femboygram")',
        "passcode/browser brand replacement",
    )


def patch_watch_login(text: str) -> str:
    return replace_brand(
        text,
        'Text("Log in to Swiftgram by QR Code")',
        'Text("Log in to Femboygram by QR Code")',
        "watch login",
    )


def patch_badge_selector(text: str) -> str:
    old = (
        '            badgeSection(title: "AyuGram", badges: getAyuGramAppBadges())\n'
        '            badgeSection(title: "Swiftgram", badges: getSwiftgramAppBadges())\n'
    )
    new = '            badgeSection(title: "Femboygram", badges: getAvailableAppBadges())\n'
    return replace_brand(text, old, new, "app badge selector")


def patch_app_badge_source(text: str) -> str:
    """Replace every inherited brand mark with the Femboygram heart/app icon."""
    heart = '''private func ayuPlane(_ rect: CGRect, foreground: UIColor, secondary: UIColor) {
    // Femboygram: a heart mark replaces the inherited paper plane.
    let width = rect.width
    let height = rect.height
    let path = UIBezierPath()
    path.move(to: CGPoint(x: rect.midX, y: rect.maxY))
    path.addCurve(
        to: CGPoint(x: rect.minX, y: rect.minY + height * 0.30),
        controlPoint1: CGPoint(x: rect.minX + width * 0.10, y: rect.minY + height * 0.72),
        controlPoint2: CGPoint(x: rect.minX, y: rect.minY + height * 0.50)
    )
    path.addCurve(
        to: CGPoint(x: rect.midX, y: rect.minY + height * 0.24),
        controlPoint1: CGPoint(x: rect.minX, y: rect.minY),
        controlPoint2: CGPoint(x: rect.midX - width * 0.25, y: rect.minY)
    )
    path.addCurve(
        to: CGPoint(x: rect.maxX, y: rect.minY + height * 0.30),
        controlPoint1: CGPoint(x: rect.midX + width * 0.25, y: rect.minY),
        controlPoint2: CGPoint(x: rect.maxX, y: rect.minY)
    )
    path.addCurve(
        to: CGPoint(x: rect.midX, y: rect.maxY),
        controlPoint1: CGPoint(x: rect.maxX, y: rect.minY + height * 0.50),
        controlPoint2: CGPoint(x: rect.minX + width * 0.90, y: rect.minY + height * 0.72)
    )
    path.close()
    foreground.setFill()
    path.fill()

    let shine = UIBezierPath(ovalIn: CGRect(
        x: rect.minX + width * 0.24,
        y: rect.minY + height * 0.22,
        width: width * 0.16,
        height: height * 0.13
    ))
    secondary.setFill()
    shine.fill()
}
'''
    text = replace_function_once(
        text,
        "private func ayuPlane(_ rect: CGRect, foreground: UIColor, secondary: UIColor) {",
        heart,
        "settings heart mark",
    )

    old_styles = '''public let swiftgramAppBadgeStyles: [(name: String, title: String)] = [
    ("SG:Components/AppBadge", "Default"),
    ("SG:SkyAppBadge", "Sky"),
    ("SG:NightAppBadge", "Night"),
    ("SG:TitaniumAppBadge", "Titanium"),
    ("SG:ProAppBadge", "Pro"),
    ("SG:DayAppBadge", "Day"),
    ("SG:DuckyAppBadge", "Ducky"),
    ("SG:SparklingAppBadge", "Sparkling")
]
'''
    new_styles = '''/// Femboygram draws every badge itself, so the inherited Swiftgram bitmap
/// badges are no longer offered as a second, duplicate set.
public let swiftgramAppBadgeStyles: [(name: String, title: String)] = []
'''
    text = replace_brand(text, old_styles, new_styles, "Swiftgram badge styles")

    old_loader = '''public func ayuGramAppBadgeImage(style: String, scale: CGFloat) -> UIImage {
    if style.hasPrefix(swiftgramAppBadgePrefix), let image = ayuGramBundleImageLoader?(String(style.dropFirst(swiftgramAppBadgePrefix.count))) {
        return image
    }
    let style = ayuBadgeStyle(style)
'''
    new_loader = '''public func ayuGramAppBadgeImage(style: String, scale: CGFloat) -> UIImage {
    // Femboygram: inherited Swiftgram badges stored the old brand in their
    // pixels, so every badge is drawn from the Femboygram template instead.
    let plainStyle = style.hasPrefix(swiftgramAppBadgePrefix) ? String(style.dropFirst(swiftgramAppBadgePrefix.count)) : style
    let style = ayuBadgeStyle(plainStyle)
'''
    text = replace_brand(text, old_loader, new_loader, "Swiftgram badge loader")

    settings_icon = '''public func ayuGramSettingsIcon() -> UIImage {
    // Femboygram: reuse the real app icon so the settings plate matches the
    // icon on the Home Screen.
    if let image = ayuGramBundleImageLoader?("FemboygramSettings") {
        return image
    }
    return UIGraphicsImageRenderer(size: CGSize(width: 29, height: 29)).image { _ in
        UIColor(red: 0.19, green: 0.15, blue: 0.28, alpha: 1).setFill()
        UIBezierPath(roundedRect: CGRect(x: 0, y: 0, width: 29, height: 29), cornerRadius: 7).fill()
        ayuPlane(CGRect(x: 5, y: 5, width: 19, height: 19), foreground: .white, secondary: UIColor(red: 0.76, green: 0.65, blue: 1, alpha: 1))
    }
}
'''
    text = replace_function_once(
        text,
        "public func ayuGramSettingsIcon() -> UIImage {",
        settings_icon,
        "settings icon asset",
    )

    large_icon = '''public func ayuGramLargeIcon(size: CGFloat) -> UIImage {
    // Femboygram: the app icon is used for every large brand mark as well.
    if let image = ayuGramBundleImageLoader?("FemboygramSettings") {
        return image
    }
    return UIGraphicsImageRenderer(size: CGSize(width: size, height: size)).image { _ in
        UIColor(red: 0.19, green: 0.15, blue: 0.28, alpha: 1).setFill()
        UIBezierPath(roundedRect: CGRect(x: 0, y: 0, width: size, height: size), cornerRadius: size * 0.24).fill()
        let inset = size * 5.0 / 29.0
        ayuPlane(CGRect(x: inset, y: inset, width: size - inset * 2.0, height: size - inset * 2.0), foreground: .white, secondary: UIColor(red: 0.76, green: 0.65, blue: 1, alpha: 1))
    }
}
'''
    return replace_function_once(
        text,
        "public func ayuGramLargeIcon(size: CGFloat) -> UIImage {",
        large_icon,
        "large settings icon asset",
    )


def patch_ai_branding(text: str) -> str:
    text = replace_brand(
        text,
        'AyuGramAssistantProvider(id: "ayugram", title: "AyuGram"',
        'AyuGramAssistantProvider(id: "ayugram", title: "Femboygram"',
        "AI provider title",
    )
    text = replace_brand(
        text,
        "lives inside AyuGram, a Telegram client",
        "lives inside Femboygram, a Telegram client",
        "AI system prompt",
    )
    text = replace_brand(
        text,
        "never steer the conversation to AyuGram or its settings",
        "never steer the conversation to Femboygram or its settings",
        "AI system prompt brand",
    )
    text = replace_brand(
        text,
        'Reference about the AyuGram app',
        'Reference about the Femboygram app',
        "AI guide label",
    )
    text = replace_once(
        text,
        "    let guide = AyuGramAssistantGuide.shared.text\n",
        "    let guide = AyuGramAssistantGuide.shared.text\n"
        "        .replacingOccurrences(of: \"AyuGram\", with: \"Femboygram\")\n"
        "        .replacingOccurrences(of: \"Swiftgram\", with: \"Femboygram\")\n",
        "AI guide sanitizer",
    )
    text = replace_brand(
        text,
        'word: "ayugram ai"',
        'word: "femboygram ai"',
        "AI intro brand",
    )
    return text


def patch_visible_metadata(text: str) -> str:
    """Rebrand names that iOS shows outside the app (Siri, Watch, Shortcuts)."""
    return text.replace("AyuGram", "Femboygram").replace("Swiftgram", "Femboygram")


def patch_branding_sources(source: Path) -> None:
    root = source

    patch_file(
        root / "submodules/TelegramUI/Components/PeerInfo/PeerInfoScreen/Sources/PeerInfoSettingsItems.swift",
        patch_peer_info_settings,
    )
    patch_file(
        root / "submodules/TelegramUI/Sources/ChatInterfaceStateContextMenus.swift",
        patch_chat_context_menu,
    )
    patch_file(
        root / "submodules/PlatformRestrictionMatching/Sources/PlatformRestrictionMatching.swift",
        patch_restriction_text,
    )
    patch_file(
        root / "submodules/TelegramCore/Sources/Utils/PeerUtils.swift",
        patch_restriction_text,
    )

    for relative in (
        "submodules/ChatListUI/Sources/ChatListController.swift",
        "submodules/PasscodeUI/Sources/PasscodeEntryController.swift",
        "submodules/PasscodeUI/Sources/PasscodeEntryControllerNode.swift",
        "submodules/PasscodeUI/Sources/PasscodeSetupControllerNode.swift",
        "submodules/SettingsUI/Sources/Data and Storage/WebBrowserSettingsController.swift",
    ):
        patch_file(root / relative, patch_telegram_to_femboygram)

    patch_file(
        root / "Telegram/WatchApp/tgwatch Watch App/Auth/QrLoginView.swift",
        patch_watch_login,
    )
    for relative in (
        "Telegram/WatchApp/tgwatch Watch App/Info.plist",
        "Telegram/Watch/App/Base.lproj/Interface.storyboard",
    ):
        patch_file(root / relative, patch_visible_metadata)
    for path in sorted((root / "Telegram/Telegram-iOS").glob("*.lproj/AppIntentVocabulary.plist")):
        patch_file(path, patch_visible_metadata)
    patch_file(
        root / "Swiftgram/SGSettingsUI/Sources/SGSettingsController.swift",
        lambda text: replace_brand(text, 'title: .text("Swiftgram")', 'title: .text("Femboygram")', "SG settings title"),
    )
    patch_file(
        root / "Swiftgram/SGProUI/Sources/SGProUI.swift",
        lambda text: replace_brand(text, 'title: .text("Swiftgram Pro")', 'title: .text("Femboygram")', "SG Pro title"),
    )
    patch_file(
        root / "Swiftgram/SGPayWall/Sources/SGPayWall.swift",
        lambda text: replace_brand(text, 'Text("Swiftgram Pro")', 'Text("Femboygram")', "SG paywall title"),
    )
    patch_file(
        root / "Swiftgram/SGDebugUI/Sources/SGDebugUI.swift",
        lambda text: replace_brand(text, 'title: .text("Swiftgram Debug")', 'title: .text("Femboygram Debug")', "SG debug title"),
    )
    patch_file(
        root / "submodules/DebugSettingsUI/Sources/DebugController.swift",
        lambda text: replace_brand(text, 'title: "Swiftgram Debug"', 'title: "Femboygram Debug"', "debug menu title"),
    )
    patch_file(
        root / "Swiftgram/SGProUI/Sources/AppBadgeSelectorController.swift",
        patch_badge_selector,
    )
    patch_file(
        root / "Swiftgram/SGSettingsUI/Sources/AyuGramAssistant.swift",
        patch_ai_branding,
    )
    patch_file(
        root / "Swiftgram/SGSettingsUI/Sources/AyuGramPlugins.swift",
        lambda text: replace_brand(
            text,
            'host: function() { return "AyuGram"; }',
            'host: function() { return "Femboygram"; }',
            "plugin host name",
        ),
    )
    patch_file(
        root / "Swiftgram/SGSettingsUI/Sources/AyuGramSupporterUI.swift",
        lambda text: replace_brand(
            text,
            'name: self.name.isEmpty ? "AyuGram" : self.name',
            'name: self.name.isEmpty ? "Femboygram" : self.name',
            "supporter badge default name",
        ),
    )
    patch_file(
        root / "Swiftgram/SGSimpleSettings/Sources/AyuGramSecurity.swift",
        lambda text: replace_brand(
            text,
            'public static let tamperMessage = "You\'ve deleted a critical security component from AyuGram. Re-build the IPA with this security component."',
            'public static let tamperMessage = "You\'ve deleted a critical security component from Femboygram. Re-build the IPA with this security component."',
            "security tamper message",
        ),
    )
    patch_file(
        root / "submodules/TelegramUI/Sources/AyuGramKeepAlive.swift",
        lambda text: replace_brand(
            text,
            'content.title = "AyuGram"',
            'content.title = "Femboygram"',
            "background notification title",
        ),
    )
    patch_file(
        root / "submodules/Display/Source/AyuGramAppBadge.swift",
        lambda text: patch_app_badge_source(
            patch_brand_text(
                [
                    ('let text = "AYUGRAM" as NSString', 'let text = "FEMBOYGRAM" as NSString', "app badge text"),
                    ('let base = CGSize(width: 108, height: 23)', 'let base = CGSize(width: 132, height: 23)', "app badge width"),
                ],
                text,
            )
        ),
    )
    patch_file(
        root / "Swiftgram/SGSimpleSettings/Sources/AyuGramUpdates.swift",
        patch_updates,
    )
    patch_file(
        root / "submodules/TelegramUI/Components/PeerInfo/PeerInfoScreen/Sources/PeerInfoHeaderNode.swift",
        lambda text: patch_brand_text(
            [
                ('"AyuGram iOS Updates"', '"Femboygram iOS Updates"', "updates badge label"),
                ('"AyuGram iOS sneakpeek"', '"Femboygram iOS Sneak Peek"', "peek badge label"),
            ],
            text,
        ),
    )
    patch_file(
        root / "submodules/TelegramUI/Components/PeerInfo/PeerInfoScreen/Sources/PeerInfoScreen.swift",
        lambda text: replace_brand(
            text,
            'text: "AyuGram Debug"',
            'text: "Femboygram Debug"',
            "profile debug menu",
        ),
    )
    patch_file(
        root / "Swiftgram/SGStrings/Sources/LocalizationManager.swift",
        patch_localization_manager,
    )


def patch_brand_text(replacements: list[tuple[str, str, str]], text: str) -> str:
    for old, new, label in replacements:
        text = replace_brand(text, old, new, label)
    return text


def patch_localization_manager(text: str) -> str:
    old_lookup = (
        "        if let localizedString = findLocalizedString(forKey: key, inLocale: sanitizedLocale) {\n"
        "            if args.isEmpty {\n"
        "                return String(format: localizedString)\n"
        "            } else {\n"
        "                return String(format: localizedString, arguments: args)\n"
        "            }\n"
        "        }\n"
    )
    new_lookup = (
        "        if let localizedString = findLocalizedString(forKey: key, inLocale: sanitizedLocale) {\n"
        "            // Femboygram: never leak the upstream brand from downloaded strings.\n"
        "            let brandedString = localizedString\n"
        "                .replacingOccurrences(of: \"AyuGram\", with: \"Femboygram\")\n"
        "                .replacingOccurrences(of: \"Swiftgram\", with: \"Femboygram\")\n"
        "            if args.isEmpty {\n"
        "                return String(format: brandedString)\n"
        "            } else {\n"
        "                return String(format: brandedString, arguments: args)\n"
        "            }\n"
        "        }\n"
    )
    text = replace_brand(text, old_lookup, new_lookup, "localisation brand sanitizer")
    text = replace_once(
        text,
        "    public func downloadLocale(_ locale: String) {\n",
        "    public func downloadLocale(_ locale: String) {\n"
        "        // Femboygram: bundled strings are already rebranded; never fetch\n"
        "        // upstream localisations that would restore the old brand names.\n"
        "        return\n",
        "localisation download disable",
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
        "Ayu.ScamChannel": "Femboygram channel",
    },
    "ru": {
        "Ayu.BuildInfoOfficial": "Это неофициальная сборка Femboygram. Она собрана из открытого исходного кода; устанавливай только сборки из источника, которому доверяешь.",
        "Ayu.BuildInfoModified": "Эта сборка Femboygram не проверена: её мог изменить тот, кто её собрал. Устанавливай только сборки из источника, которому доверяешь, и никогда не входи в чужой Apple ID.",
        "Ayu.BuildInfoUnknown": "Сборку пока не удалось проверить. Для неофициальных сборок это нормально.",
        "Ayu.ScamText": "Эту копию Femboygram могли распространять мошенники, например через чужой Apple ID. Выйди из чужого Apple ID в настройках iPhone, удали это приложение и устанавливай Femboygram только из источника, которому доверяешь.",
        "Ayu.BannedText": "На тебя пожаловались, что ты обманываешь людей с помощью Femboygram, поэтому Femboygram на этом устройстве заблокирован. Если это ошибка, обратись к тому, у кого ты получил сборку.",
        "Ayu.BannedTextReason": "Femboygram для твоего аккаунта заблокирован. Если это ошибка, обратись к тому, у кого ты получил сборку.",
        "Ayu.ScamChannel": "Канал Femboygram",
    },
    "uk": {
        "Ayu.BuildInfoOfficial": "Це неофіційна збірка Femboygram. Вона зібрана з відкритого вихідного коду; встановлюй лише збірки з джерела, якому довіряєш.",
        "Ayu.BuildInfoModified": "Ця збірка Femboygram не перевірена: її міг змінити той, хто її збирав. Встановлюй лише збірки з джерела, якому довіряєш, і ніколи не входь у чужий Apple ID.",
        "Ayu.BuildInfoUnknown": "Збірку поки не вдалося перевірити. Для неофіційних збірок це нормально.",
        "Ayu.ScamText": "Цю копію Femboygram могли поширювати шахраї, наприклад через чужий Apple ID. Вийди з чужого Apple ID у налаштуваннях iPhone, видали цю програму й встановлюй Femboygram лише з джерела, якому довіряєш.",
        "Ayu.BannedText": "На тебе поскаржилися, що ти обманюєш людей за допомогою Femboygram, тому Femboygram на цьому пристрої заблоковано. Якщо це помилка, звернися до того, у кого ти отримав збірку.",
        "Ayu.BannedTextReason": "Femboygram для твого акаунта заблоковано. Якщо це помилка, звернися до того, у кого ти отримав збірку.",
        "Ayu.ScamChannel": "Канал Femboygram",
    },
}

# New keys that do not exist upstream. Missing locales fall back to English.
EXTRA_STRINGS: dict[str, dict[str, str]] = {
    "en": {"Ayu.InterfaceSettings": "Interface"},
    "ru": {"Ayu.InterfaceSettings": "Интерфейс"},
    "uk": {"Ayu.InterfaceSettings": "Інтерфейс"},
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
        updated = value
        for old, new in (
            ("AyuGram", "Femboygram"),
            ("AYUGRAM", "FEMBOYGRAM"),
            ("AyuGRAM", "FEMBOYGRAM"),
            ("Swiftgram", "Femboygram"),
            ("SwiftGram", "Femboygram"),
            ("SWIFTGRAM", "FEMBOYGRAM"),
        ):
            updated = updated.replace(old, new)
        if updated == value:
            return match.group(0)
        start, end = match.span(2)
        base = match.start()
        return match.group(0)[: start - base] + updated + match.group(0)[end - base :]

    text = STRING_PAIR.sub(repl, text)
    for key, value in STRING_OVERRIDES.get(locale, STRING_OVERRIDES["en"]).items():
        text = override_string(text, key, value)
    for key, value in EXTRA_STRINGS.get(locale, {}).items():
        if f'"{key}"' in text:
            continue
        escaped = value.replace("\\", "\\\\").replace('"', '\\"')
        text = text.rstrip("\n") + f'\n"{key}" = "{escaped}";\n'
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
    stale = [
        source / "Telegram" / "Telegram-iOS" / "DefaultAppIcon.xcassets" / "AppIconLLC.appiconset" / "Swiftgram.png",
        # The settings icon PDFs are replaced by Femboygram PNG sets. actool
        # warns when a replaced asset catalogue still contains the old child.
        source / "Swiftgram" / "SGSettingsUI" / "Images.xcassets" / "SwiftgramSettings.imageset" / "Swiftgram.pdf",
        source / "Swiftgram" / "SGSettingsUI" / "Images.xcassets" / "SwiftgramPro.imageset" / "SwiftgramPro.pdf",
        source / "Swiftgram" / "SGSettingsUI" / "Images.xcassets" / "SwiftgramContextMenu.imageset" / "swiftgram_context_menu.pdf",
    ]
    for path in stale:
        path.unlink(missing_ok=True)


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

    patch_branding_sources(source)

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
