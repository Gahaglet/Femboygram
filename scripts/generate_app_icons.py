#!/usr/bin/env python3
"""Generate every Femboygram icon asset from icon-source.jpg.

The script is deterministic and uses only Pillow. It writes:

* icon.png (1024x1024 preview used by the README and GitHub)
* overlay/Telegram/Telegram-iOS/DefaultAppIcon.xcassets/AppIconLLC.appiconset
  (the classic asset catalogue with all iPhone/iPad sizes)
* overlay/Telegram/Telegram-iOS/Swiftgram.icon (Icon Composer bundle used by
  iOS 26 and by the Bazel app_icons attribute)

Run from the repository root:

    python scripts/generate_app_icons.py
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Iterable

from PIL import Image, ImageDraw, ImageOps

REPO_ROOT = Path(__file__).resolve().parent.parent
SOURCE = REPO_ROOT / "icon-source.jpg"
OVERLAY = REPO_ROOT / "overlay" / "Telegram" / "Telegram-iOS"
SWIFTGRAM_OVERLAY = REPO_ROOT / "overlay" / "Swiftgram"

WATCH_ICON_TARGETS = [
    REPO_ROOT
    / "overlay/Telegram/Watch/App/Assets.xcassets/AppIcon.appiconset/Swiftgram.png",
    REPO_ROOT
    / "overlay/Telegram/WatchApp/tgwatch Watch App/Assets.xcassets/AppIcon.appiconset/Swiftgram.png",
]

# (idiom, size in points, scale)
APP_ICON_SIZES: list[tuple[str, float, int]] = [
    ("iphone", 20.0, 2),
    ("iphone", 20.0, 3),
    ("iphone", 29.0, 2),
    ("iphone", 29.0, 3),
    ("iphone", 40.0, 2),
    ("iphone", 40.0, 3),
    ("iphone", 60.0, 2),
    ("iphone", 60.0, 3),
    # iPad 1x slots only apply to apps targeting iOS 9 or older. The client
    # targets iOS 15, so actool rejects them as invalid.
    ("ipad", 20.0, 2),
    ("ipad", 29.0, 2),
    ("ipad", 40.0, 2),
    ("ipad", 76.0, 2),
    ("ipad", 83.5, 2),
]


def _format_points(value: float) -> str:
    return f"{value:g}x{value:g}"


def _pixel_size(points: float, scale: int) -> int:
    return int(round(points * scale))


def _load_square(source: Path, size: int = 1024) -> Image.Image:
    if not source.is_file():
        raise SystemExit(f"Missing source image: {source}")
    image = Image.open(source)
    image = ImageOps.exif_transpose(image).convert("RGB")
    if image.width != image.height:
        side = min(image.width, image.height)
        left = (image.width - side) // 2
        top = (image.height - side) // 2
        image = image.crop((left, top, left + side, top + side))
    return image.resize((size, size), Image.Resampling.LANCZOS)


def _save_png(image: Image.Image, target: Path, size: int) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    resized = image if image.width == size else image.resize((size, size), Image.Resampling.LANCZOS)
    resized.save(target, format="PNG", optimize=True)


def _rounded_icon(master: Image.Image, size: int) -> Image.Image:
    image = master.resize((size, size), Image.Resampling.LANCZOS).convert("RGBA")
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        (0, 0, size - 1, size - 1),
        radius=round(size * 0.2237),
        fill=255,
    )
    image.putalpha(mask)
    return image


def _save_rounded_png(master: Image.Image, target: Path, size: int) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    _rounded_icon(master, size).save(target, format="PNG", optimize=True)


def _heart_glyph(size: int) -> Image.Image:
    """A transparent heart for tintable UI icons."""
    import math

    points: list[tuple[float, float]] = []
    steps = 360
    for index in range(steps):
        angle = 2.0 * math.pi * index / steps
        x = 16.0 * math.sin(angle) ** 3
        y = (
            13.0 * math.cos(angle)
            - 5.0 * math.cos(2.0 * angle)
            - 2.0 * math.cos(3.0 * angle)
            - math.cos(4.0 * angle)
        )
        points.append((x, y))
    xs = [point[0] for point in points]
    ys = [point[1] for point in points]
    scale = size * 0.86 / max(max(xs) - min(xs), max(ys) - min(ys))
    center_x = (max(xs) + min(xs)) / 2.0
    center_y = (max(ys) + min(ys)) / 2.0
    pixels = [
        (
            size / 2.0 + (x - center_x) * scale,
            size / 2.0 - (y - center_y) * scale,
        )
        for x, y in points
    ]
    image = Image.new("RGBA", (size, size), (255, 255, 255, 0))
    ImageDraw.Draw(image).polygon(pixels, fill=(255, 255, 255, 255))
    return image


def _write_asset_contents(folder: Path, entries: list[dict[str, str]], **extra) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    contents = {"images": entries, "info": {"author": "xcode", "version": 1}}
    contents.update(extra)
    (folder / "Contents.json").write_text(
        json.dumps(contents, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def generate_watch_icons(master: Image.Image) -> None:
    for target in WATCH_ICON_TARGETS:
        _save_png(master, target, 1024)


def generate_inapp_assets(master: Image.Image) -> None:
    """Replace the Swiftgram/AyuGram brand images used inside the app."""
    assets = SWIFTGRAM_OVERLAY / "SGSettingsUI" / "Images.xcassets"

    settings = assets / "FemboygramSettings.imageset"
    for scale, size in ((2, 58), (3, 87)):
        _save_rounded_png(master, settings / f"FemboygramSettings@{scale}x.png", size)
    _write_asset_contents(
        settings,
        [
            {"filename": "FemboygramSettings@2x.png", "idiom": "universal", "scale": "2x"},
            {"filename": "FemboygramSettings@3x.png", "idiom": "universal", "scale": "3x"},
        ],
    )

    for name in ("SwiftgramSettings", "SwiftgramPro"):
        folder = assets / f"{name}.imageset"
        for scale, size in ((2, 58), (3, 87)):
            _save_rounded_png(master, folder / f"Femboygram@{scale}x.png", size)
        _write_asset_contents(
            folder,
            [
                {"filename": "Femboygram@2x.png", "idiom": "universal", "scale": "2x"},
                {"filename": "Femboygram@3x.png", "idiom": "universal", "scale": "3x"},
            ],
        )

    glyph = assets / "SwiftgramContextMenu.imageset"
    for scale, size in ((2, 58), (3, 87)):
        image = _heart_glyph(size)
        target = glyph / f"FemboygramContextMenu@{scale}x.png"
        target.parent.mkdir(parents=True, exist_ok=True)
        image.save(target, format="PNG", optimize=True)
    _write_asset_contents(
        glyph,
        [
            {"filename": "FemboygramContextMenu@2x.png", "idiom": "universal", "scale": "2x"},
            {"filename": "FemboygramContextMenu@3x.png", "idiom": "universal", "scale": "3x"},
        ],
        properties={"template-rendering-intent": "template"},
    )

    channel = assets / "AyuUpdatesChannel.imageset"
    for scale, size in ((2, 58), (3, 87)):
        _save_rounded_png(master, channel / f"AyuUpdatesChannel@{scale}x.png", size)


def generate_appiconset(master: Image.Image, root: Path) -> None:
    appiconset = root / "DefaultAppIcon.xcassets" / "AppIconLLC.appiconset"
    appiconset.mkdir(parents=True, exist_ok=True)
    # Drop icons from previous runs so actool never sees unassigned children.
    for stale in appiconset.glob("AppIcon-*.png"):
        stale.unlink()

    images: list[dict[str, str]] = []
    for idiom, points, scale in APP_ICON_SIZES:
        pixels = _pixel_size(points, scale)
        filename = f"AppIcon-{points:g}@{scale}x.png"
        _save_png(master, appiconset / filename, pixels)
        images.append(
            {
                "filename": filename,
                "idiom": idiom,
                "scale": f"{scale}x",
                "size": _format_points(points),
            }
        )

    marketing = "AppIcon-1024.png"
    _save_png(master, appiconset / marketing, 1024)
    images.append(
        {
            "filename": marketing,
            "idiom": "ios-marketing",
            "scale": "1x",
            "size": "1024x1024",
        }
    )

    contents = {
        "images": images,
        "info": {"author": "xcode", "version": 1},
    }
    (appiconset / "Contents.json").write_text(
        json.dumps(contents, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    (root / "DefaultAppIcon.xcassets" / "Contents.json").write_text(
        json.dumps({"info": {"author": "xcode", "version": 1}}, indent=2) + "\n",
        encoding="utf-8",
    )


def generate_icon_composer(master: Image.Image, root: Path) -> None:
    bundle = root / "Swiftgram.icon"
    assets = bundle / "Assets"
    assets.mkdir(parents=True, exist_ok=True)
    _save_png(master, assets / "Femboygram.png", 1024)

    icon = {
        "fill": {
            "linear-gradient": [
                "srgb:1.00000,0.47843,0.75294,1.00000",
                "srgb:1.00000,0.20392,0.55294,1.00000",
            ],
            "orientation": {
                "start": {"x": 0.5, "y": 0.0},
                "stop": {"x": 0.5, "y": 1.0},
            },
        },
        "groups": [
            {
                "layers": [
                    {
                        "image-name": "Femboygram.png",
                        "name": "Femboygram",
                        "glass": False,
                        "opacity-specializations": [{"value": 1}],
                    }
                ],
                "shadow": {"kind": "neutral", "opacity": 0.35},
                "translucency": {"enabled": False, "value": 0},
            }
        ],
        "supported-platforms": {"squares": "shared"},
    }
    (bundle / "icon.json").write_text(
        json.dumps(icon, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def generate_preview(master: Image.Image) -> None:
    _save_png(master, REPO_ROOT / "icon.png", 1024)


def generate_alternate_icons(master: Image.Image) -> None:
    """Keep the long-press icon picker on-brand.

    Every alternate icon shipped by Telegram is replaced with the Femboygram art
    tinted towards the variant's palette. The set is intentionally small: two
    PNGs per catalogue entry, matching the files the upstream BUILD expects.
    """

    variants = {
        "BlueIcon": (0.35, 0.65, 1.0),
        "New2": (0.55, 0.85, 1.0),
        "New1": (0.45, 0.75, 1.0),
        "BlackIcon": (0.10, 0.10, 0.12),
        "BlueClassicIcon": (0.20, 0.45, 0.90),
        "BlackClassicIcon": (0.08, 0.08, 0.10),
        "BlueFilledIcon": (0.25, 0.55, 1.0),
        "BlackFilledIcon": (0.12, 0.12, 0.14),
        "WhiteFilledIcon": (0.95, 0.95, 0.97),
        "Premium": (0.98, 0.78, 0.35),
        "PremiumBlack": (0.15, 0.13, 0.10),
        "PremiumTurbo": (0.55, 0.25, 0.95),
        "SGDefault": (1.0, 0.45, 0.72),
        "SGBlack": (0.10, 0.10, 0.12),
        "SGLegacy": (0.45, 0.55, 0.75),
        "SGInverted": (0.95, 0.95, 0.97),
        "SGWhite": (0.98, 0.98, 1.0),
        "SGNight": (0.20, 0.22, 0.35),
        "SGSky": (0.35, 0.75, 1.0),
        "SGTitanium": (0.55, 0.55, 0.58),
        "SGNeon": (1.0, 0.20, 0.65),
        "SGNeonBlue": (0.20, 0.75, 1.0),
        "SGGlass": (0.70, 0.85, 0.95),
        "SGSparkling": (1.0, 0.75, 0.85),
        "SGBeta": (0.35, 0.85, 0.55),
        "SGPro": (0.95, 0.70, 0.25),
        "SGGold": (0.95, 0.75, 0.30),
        "SGDucky": (1.0, 0.85, 0.20),
        "SGDay": (1.0, 0.60, 0.40),
    }

    for name, tint in variants.items():
        folder = OVERLAY / f"{name}.alticon"
        folder.mkdir(parents=True, exist_ok=True)
        overlay = Image.new("RGB", master.size, tuple(int(c * 255) for c in tint))
        tinted = Image.blend(master, overlay, 0.22)
        _save_png(tinted, folder / f"{name}@2x.png", 120)
        _save_png(tinted, folder / f"{name}@3x.png", 180)


def main(argv: Iterable[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=SOURCE)
    parser.add_argument("--overlay", type=Path, default=OVERLAY)
    parser.add_argument(
        "--skip-alternates",
        action="store_true",
        help="Do not regenerate the optional alternate icon set",
    )
    args = parser.parse_args(argv)

    master = _load_square(args.source)
    generate_preview(master)
    generate_appiconset(master, args.overlay)
    generate_icon_composer(master, args.overlay)
    generate_watch_icons(master)
    generate_inapp_assets(master)
    if not args.skip_alternates:
        generate_alternate_icons(master)
    print(f"Generated icons in {args.overlay}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
