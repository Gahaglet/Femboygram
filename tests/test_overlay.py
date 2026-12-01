"""Fast checks that do not need macOS, Xcode, Bazel, or the base checkout."""
from __future__ import annotations

from pathlib import Path
import json
import plistlib
import sys
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "ci"))
sys.path.insert(0, str(ROOT / "scripts"))

import check_overlay  # noqa: E402
import femboygram_ci  # noqa: E402
import verify_ipa  # noqa: E402
import apply_overlay  # noqa: E402


class OverlayRepositoryTests(unittest.TestCase):
    def test_repository_checks_pass(self):
        check_overlay.check_overlay(ROOT)

    def test_patch_strings_is_idempotent(self):
        source = '"Ayu.SessionLog" = "AyuGram log";\n// AyuGram\n'
        once = apply_overlay.patch_strings(source)
        twice = apply_overlay.patch_strings(once)
        self.assertIn('"Femboygram log"', once)
        self.assertEqual(once, twice)
        self.assertNotIn("AyuGram", once)

    def test_security_strings_do_not_claim_an_official_build(self):
        source = (
            '"Ayu.BuildInfoOfficial" = "This is the official AyuGram build from @ayugramiosupdates.";\n'
            '"Ayu.BuildInfoModified" = "Download AyuGram only from @ayugramiosupdates.";\n'
            '"Ayu.ScamText" = "Delete this app and download AyuGram only from @ayugramiosupdates.";\n'
        )
        once = apply_overlay.patch_strings(source, "en")
        twice = apply_overlay.patch_strings(once, "en")
        self.assertNotIn("@ayugramiosupdates", once)
        self.assertNotIn("is the official Femboygram build", once)
        self.assertIn("unofficial Femboygram build", once)
        self.assertEqual(once, twice)

    def test_telegram_build_patch_is_idempotent(self):
        source = (
            "alternate_icon_folders = [\n"
            '    "AyuClassic",\n'
            '    "AyuPurple",\n'
            '    "AyuRed",\n'
            '    "BlueIcon",\n'
            "]\n"
            'composer_icon_folders = ["AyuGram"]\n'
            '    app_icons = [ ":{}_icon".format(name) for name in composer_icon_folders ],\n'
            "    <string>AyuGram</string>\n"
            "    <string>Open in AyuGram</string>\n"
        )
        once = apply_overlay.patch_telegram_build(source)
        twice = apply_overlay.patch_telegram_build(once)
        self.assertNotIn("AyuClassic", once)
        self.assertIn('composer_icon_folders = []', once)
        self.assertIn('app_icons = [":DefaultAppIcon"]', once)
        self.assertIn('primary_app_icon = "AppIconLLC"', once)
        self.assertNotIn("<string>AyuGram</string>", once)
        self.assertEqual(once, twice)

    def test_composer_patch_is_idempotent(self):
        source = (
            "    public var isAIEnabled: Bool = false\n"
            "        self.sendActionButtons.sendButtonLongPressed = { [weak self] node, gesture in\n"
            "            self?.interfaceInteraction?.displaySendMessageOptions(node, gesture)\n"
            "        }\n"
            "    @objc func sendButtonPressed() {\n"
        )
        once = apply_overlay.patch_composer_source(source)
        twice = apply_overlay.patch_composer_source(once)
        self.assertIn("femboygramPeerId", once)
        self.assertIn("FemboygramComposer.shouldIntercept", once)
        self.assertEqual(once, twice)

    def test_peer_info_merges_legacy_plates(self):
        source = (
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
            '    items[.swiftgram]!.append(PeerInfoScreenDisclosureItem(id: 0, text: "Swiftgram Pro", icon: PresentationResourcesSettings.swiftgramPro, action: {\n'
            "        interaction.openSettings(.swiftgramPro)\n"
            "    }))\n"
            '    items[.swiftgram]!.append(PeerInfoScreenDisclosureItem(id: 1, label: swiftgramLabel, text: "Swiftgram", icon: PresentationResourcesSettings.swiftgram, action: {\n'
            "        interaction.openSettings(.swiftgram)\n"
            "    }))\n"
            "\n"
            '    items[.swiftgram]!.append(PeerInfoScreenDisclosureItem(id: 2, text: "AyuGram", icon: ayuGramSettingsIcon(), action: {\n'
            "        interaction.openSettings(.ayuGramPrivacy)\n"
            "    }))\n"
        )
        once = apply_overlay.patch_peer_info_settings(source)
        twice = apply_overlay.patch_peer_info_settings(once)
        self.assertIn('text: "Femboygram"', once)
        self.assertNotIn('"Swiftgram Pro"', once)
        self.assertNotIn('text: "Swiftgram"', once)
        self.assertNotIn('text: "AyuGram"', once)
        self.assertEqual(once, twice)

    def test_chat_and_badge_selectors_branded(self):
        menu = apply_overlay.patch_chat_context_menu('text: "Swiftgram"')
        self.assertIn('text: "Femboygram"', menu)
        self.assertEqual(menu, apply_overlay.patch_chat_context_menu(menu))

        badges = (
            '            badgeSection(title: "AyuGram", badges: getAyuGramAppBadges())\n'
            '            badgeSection(title: "Swiftgram", badges: getSwiftgramAppBadges())\n'
        )
        once = apply_overlay.patch_badge_selector(badges)
        self.assertEqual(once.count('badgeSection(title: "Femboygram"'), 1)
        self.assertNotIn("AyuGram", once)
        self.assertNotIn("Swiftgram", once)
        self.assertEqual(once, apply_overlay.patch_badge_selector(once))

    def test_uppercase_localized_brands(self):
        source = (
            '"Conversation.UpdateTelegram" = "UPDATE AYUGRAM";\n'
            '"Notifications.TelegramTones" = "SWIFTGRAM TONES";\n'
            '"PayWall.TermsURL" = "https://swiftgram.app/terms";\n'
        )
        once = apply_overlay.patch_strings(source)
        self.assertIn('"UPDATE FEMBOYGRAM"', once)
        self.assertIn('"FEMBOYGRAM TONES"', once)
        self.assertIn('https://swiftgram.app/terms', once)
        self.assertEqual(once, apply_overlay.patch_strings(once))

    def test_visible_metadata_branded(self):
        source = '<string>Swiftgram</string>\ntitle="Swiftgram"\n'
        once = apply_overlay.patch_visible_metadata(source)
        self.assertNotIn("Swiftgram", once)
        self.assertEqual(once, apply_overlay.patch_visible_metadata(once))

    def test_strings_decoder_handles_legacy_encodings(self):
        source = '"Ayu.SessionLog" = "AyuGram log";'
        cases = {
            "utf8.strings": source.encode("utf-8"),
            "utf8-bom.strings": b"\xef\xbb\xbf" + source.encode("utf-8"),
            "utf16.strings": source.encode("utf-16"),
            "utf16-le.strings": source.encode("utf-16-le"),
            "utf16-be.strings": source.encode("utf-16-be"),
            "cp1251.strings": (source[:-1] + " Привет\";").encode("cp1251"),
        }
        with tempfile.TemporaryDirectory() as temp:
            for name, data in cases.items():
                path = Path(temp) / name
                path.write_bytes(data)
                text = check_overlay.read_strings_text(path)
                self.assertIn("AyuGram", text, name)

    def test_localization_manager_disables_upstream_strings(self):
        source = (
            "        if let localizedString = findLocalizedString(forKey: key, inLocale: sanitizedLocale) {\n"
            "            if args.isEmpty {\n"
            "                return String(format: localizedString)\n"
            "            } else {\n"
            "                return String(format: localizedString, arguments: args)\n"
            "            }\n"
            "        }\n"
            "\n"
            "    public func downloadLocale(_ locale: String) {\n"
            "        fetch(locale)\n"
            "    }\n"
        )
        once = apply_overlay.patch_localization_manager(source)
        twice = apply_overlay.patch_localization_manager(once)
        self.assertIn('replacingOccurrences(of: "AyuGram", with: "Femboygram")', once)
        self.assertIn('replacingOccurrences(of: "Swiftgram", with: "Femboygram")', once)
        self.assertIn("        return\n        fetch(locale)", once)
        self.assertEqual(once, twice)

    def test_ai_branding_is_idempotent(self):
        source = (
            'AyuGramAssistantProvider(id: "ayugram", title: "AyuGram", model: "")\n'
            "You are an assistant that lives inside AyuGram, a Telegram client; never steer the conversation to AyuGram or its settings.\n"
            "Reference about the AyuGram app\n"
            "    let guide = AyuGramAssistantGuide.shared.text\n"
            'word: "ayugram ai"\n'
        )
        once = apply_overlay.patch_ai_branding(source)
        twice = apply_overlay.patch_ai_branding(once)
        self.assertIn('title: "Femboygram"', once)
        self.assertIn("lives inside Femboygram", once)
        self.assertIn("conversation to Femboygram", once)
        self.assertIn("Reference about the Femboygram app", once)
        self.assertIn('word: "femboygram ai"', once)
        self.assertEqual(once, twice)
        self.assertEqual(once.count(".replacingOccurrences(of: \"AyuGram\""), 1)


class BuildConfigurationTests(unittest.TestCase):
    VALID = {
        "TELEGRAM_API_ID": "123456",
        "TELEGRAM_API_HASH": "0123456789abcdef0123456789abcdef",
        "APPLE_TEAM_ID": "ABCDE12345",
        "APP_BUNDLE_ID": "com.example.Femboygram",
    }

    def test_valid_configuration(self):
        config = femboygram_ci.build_configuration(self.VALID)
        self.assertEqual(config["bundle_id"], "com.example.Femboygram")
        self.assertEqual(config["api_id"], "123456")
        self.assertEqual(config["is_appstore_build"], "false")

    def test_missing_secret_is_rejected(self):
        values = dict(self.VALID)
        del values["APPLE_TEAM_ID"]
        with self.assertRaises(ValueError):
            femboygram_ci.build_configuration(values)

    def test_telegram_bundle_id_is_rejected(self):
        values = dict(self.VALID)
        values["APP_BUNDLE_ID"] = "org.telegram.Femboygram"
        with self.assertRaises(ValueError):
            femboygram_ci.build_configuration(values)

    def test_bad_hash_is_rejected(self):
        values = dict(self.VALID)
        values["TELEGRAM_API_HASH"] = "not-a-hash"
        with self.assertRaises(ValueError):
            femboygram_ci.build_configuration(values)

    def test_build_number_override(self):
        self.assertEqual(femboygram_ci.build_number({"FEMBOYGRAM_BUILD_NUMBER": "42"}), 42)
        self.assertEqual(
            femboygram_ci.build_number({"GITHUB_RUN_NUMBER": "2", "GITHUB_RUN_ATTEMPT": "3"}),
            300203,
        )

    def test_configuration_file(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "config.json"
            path.write_text(
                json.dumps(
                    {
                        "bundle_id": "com.example.Femboygram",
                        "api_id": 123456,
                        "api_hash": "0123456789abcdef0123456789abcdef",
                        "team_id": "ABCDE12345",
                    }
                ),
                encoding="utf-8",
            )
            config = femboygram_ci.build_configuration({}, path)
            self.assertEqual(config["bundle_id"], "com.example.Femboygram")
            self.assertEqual(config["api_id"], "123456")

    def test_configuration_file_requires_all_keys(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "config.json"
            path.write_text(json.dumps({"bundle_id": "com.example.Femboygram"}), encoding="utf-8")
            with self.assertRaises(ValueError):
                femboygram_ci.build_configuration({}, path)


def make_ipa(path: Path, display_name: str = "Femboygram"):
    app = "Payload/Femboygram.app"
    info = {
        "CFBundleIdentifier": "com.example.Femboygram",
        "CFBundleDisplayName": display_name,
        "CFBundleName": display_name,
        "CFBundleExecutable": "Femboygram",
        "CFBundleShortVersionString": "13.2",
        "CFBundleVersion": "300001",
        "CFBundleSupportedPlatforms": ["iPhoneOS"],
        "CFBundleIcons": {"CFBundlePrimaryIcon": {"CFBundleIconName": "AppIconLLC"}},
    }
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr(app + "/Info.plist", plistlib.dumps(info))
        archive.writestr(app + "/Femboygram", b"\xcf\xfa\xed\xfe")
        archive.writestr(app + "/Assets.car", b"asset-catalogue")
        for extension in verify_ipa.REQUIRED_EXTENSIONS:
            plugin = app + "/PlugIns/" + extension + ".appex"
            plugin_info = {
                "CFBundleIdentifier": "com.example.Femboygram." + extension,
                "CFBundleExecutable": extension,
                "CFBundlePackageType": "XPC!",
            }
            archive.writestr(plugin + "/Info.plist", plistlib.dumps(plugin_info))


class VerifyIPATests(unittest.TestCase):
    def test_valid_ipa(self):
        with tempfile.TemporaryDirectory() as temporary:
            ipa = Path(temporary) / "Femboygram.ipa"
            make_ipa(ipa)
            info = verify_ipa.verify_ipa(ipa, "com.example.Femboygram", expected_version="13.2")
            self.assertEqual(info["display_name"], "Femboygram")
            self.assertEqual(len(info["extensions"]), 6)

    def test_wrong_display_name_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            ipa = Path(temporary) / "Femboygram.ipa"
            make_ipa(ipa, display_name="Telegram")
            with self.assertRaises(ValueError):
                verify_ipa.verify_ipa(ipa, "com.example.Femboygram")

    def test_provisioning_profile_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            ipa = Path(temporary) / "Femboygram.ipa"
            make_ipa(ipa)
            with zipfile.ZipFile(ipa, "a") as archive:
                archive.writestr("Payload/Femboygram.app/embedded.mobileprovision", b"profile")
            with self.assertRaises(ValueError):
                verify_ipa.verify_ipa(ipa, "com.example.Femboygram")


if __name__ == "__main__":
    unittest.main()
