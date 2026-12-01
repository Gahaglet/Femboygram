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

from PIL import Image, ImageOps

REPO_ROOT = Path(__file__).resolve().parent.parent
SOURCE = REPO_ROOT / "icon-source.jpg"
OVERLAY = REPO_ROOT / "overlay" / "Telegram" / "Telegram-iOS"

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
    if not args.skip_alternates:
        generate_alternate_icons(master)
    print(f"Generated icons in {args.overlay}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
