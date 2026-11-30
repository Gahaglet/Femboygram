#!/usr/bin/env python3
"""Structural checks for the unsigned Femboygram IPA.

The checks run on macOS in CI and on any machine for a previously downloaded
artifact: ZIP integrity, one device application, bundle identity, display name,
branded icon catalogue, required extensions, and absence of a provisioning
profile.
"""
from __future__ import annotations

import argparse
import plistlib
from pathlib import Path
import re
import zipfile

REQUIRED_EXTENSIONS = [
    "ShareExtension",
    "NotificationContentExtension",
    "NotificationServiceExtension",
    "IntentsExtension",
    "WidgetExtension",
    "BroadcastUploadExtension",
]


def _main_plist(archive: zipfile.ZipFile):
    mains = [
        name
        for name in archive.namelist()
        if re.fullmatch(r"Payload/[^/]+\.app/Info\.plist", name)
    ]
    if len(mains) != 1:
        raise ValueError("IPA must contain exactly one main application")
    return mains[0], plistlib.loads(archive.read(mains[0]))


def verify_ipa(
    path: Path,
    bundle_id: str,
    expected_display_name: str = "Femboygram",
    expected_version: str | None = None,
    require_unsigned: bool = True,
):
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError("IPA does not exist: " + str(path))
    with zipfile.ZipFile(path) as archive:
        corrupt = archive.testzip()
        if corrupt:
            raise ValueError("Corrupt IPA member: " + corrupt)

        plist_name, info = _main_plist(archive)
        app_root = plist_name.rsplit("/", 1)[0]

        if info.get("CFBundleIdentifier") != bundle_id:
            raise ValueError(
                "Unexpected bundle identifier: "
                + str(info.get("CFBundleIdentifier"))
                + " (expected "
                + bundle_id
                + ")"
            )
        display_name = info.get("CFBundleDisplayName") or info.get("CFBundleName")
        if display_name != expected_display_name:
            raise ValueError(
                "Unexpected display name: "
                + str(display_name)
                + " (expected "
                + expected_display_name
                + ")"
            )
        if "iPhoneOS" not in info.get("CFBundleSupportedPlatforms", []):
            raise ValueError("IPA is not a device build (simulator artifacts cannot be installed)")
        if expected_version and info.get("CFBundleShortVersionString") != expected_version:
            raise ValueError(
                "Unexpected app version: "
                + str(info.get("CFBundleShortVersionString"))
                + " (expected "
                + expected_version
                + ")"
            )

        executable = app_root + "/" + str(info.get("CFBundleExecutable", ""))
        if executable not in archive.namelist() or archive.getinfo(executable).file_size == 0:
            raise ValueError("Missing application executable")

        names = archive.namelist()
        if app_root + "/Assets.car" not in names:
            raise ValueError("Missing compiled asset catalogue (Assets.car)")
        has_icon_reference = any(
            key in info for key in ("CFBundleIcons", "CFBundleIcons~ipad", "CFBundleIconFiles")
        )
        if not has_icon_reference:
            raise ValueError("Info.plist has no app icon reference")
        icon_names = []
        for key in ("CFBundleIcons", "CFBundleIcons~ipad"):
            value = info.get(key)
            if isinstance(value, dict):
                primary = value.get("CFBundlePrimaryIcon")
                if isinstance(primary, dict) and primary.get("CFBundleIconName"):
                    icon_names.append(primary["CFBundleIconName"])
        if icon_names and any(name != "AppIconLLC" for name in icon_names):
            raise ValueError("Unexpected primary icon name: " + ", ".join(icon_names))

        if require_unsigned and app_root + "/embedded.mobileprovision" in names:
            raise ValueError("IPA unexpectedly contains a provisioning profile")

        plugins = sorted(
            name
            for name in names
            if re.fullmatch(re.escape(app_root) + r"/PlugIns/[^/]+\.appex/Info\.plist", name)
        )
        plugin_names = [name.split("/")[-2] for name in plugins]
        missing = [
            required
            for required in REQUIRED_EXTENSIONS
            if not any(found.startswith(required) for found in plugin_names)
        ]
        if missing:
            raise ValueError("IPA is missing app extensions: " + ", ".join(missing))

        for plugin in plugins:
            plugin_info = plistlib.loads(archive.read(plugin))
            plugin_id = plugin_info.get("CFBundleIdentifier", "")
            if not plugin_id.startswith(bundle_id + "."):
                raise ValueError("Extension bundle id is not under the app: " + plugin_id)

        return {
            "bundle_id": info.get("CFBundleIdentifier"),
            "display_name": display_name,
            "version": info.get("CFBundleShortVersionString"),
            "build": info.get("CFBundleVersion"),
            "platforms": info.get("CFBundleSupportedPlatforms"),
            "icon_names": sorted(set(icon_names)),
            "extensions": sorted(plugin_names),
            "size_bytes": path.stat().st_size,
        }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ipa", type=Path, required=True)
    parser.add_argument("--bundle-id", required=True)
    parser.add_argument("--version", default=None)
    args = parser.parse_args()
    info = verify_ipa(args.ipa, args.bundle_id, expected_version=args.version)
    print("OK: " + args.ipa.name)
    for key, value in info.items():
        print("  " + key + ": " + str(value))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
