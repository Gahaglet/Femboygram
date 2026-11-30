#!/usr/bin/env python3
"""Build the Femboygram overlay on top of the pinned AyuGram-iOS checkout.

The script is intentionally close to the upstream unsigned CI: it applies the
overlay, disables provisioning, builds a device IPA, embeds the app-group
entitlements sideloading tools expect, and writes a manifest. It never stores
credentials in the repository or in the manifest.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

BASE_REPOSITORY = "https://github.com/mapix3/AyuGram-iOS"
BASE_BRANCH = "standard"
PINNED_COMMIT = "0d1bc5b6392ff3eeae7ff66f198c8eca8bfeeea9"
PRODUCT = "Femboygram"
DEFAULT_CONFIGURATION = "release_arm64"
RULES_APPLE_SHA256 = "b6776b1c10a2c965f01259dd95ebe1b045afc5e22b3446b8ae81d44f11c3a7da"


def run(args, cwd=None, capture=False):
    # Commands contain filenames and public options, never secret values.
    print("+ " + " ".join(map(str, args)), flush=True)
    return subprocess.run(
        list(map(str, args)),
        cwd=cwd,
        check=True,
        text=True,
        stdout=subprocess.PIPE if capture else None,
    ).stdout


# Compiler diagnostics that are not errors, and the source lines quoted under them.
_QUIET_DIAGNOSTIC = re.compile(r"^\S+:\d+:\d+: (warning|note|remark): ")
_PROGRESS = re.compile(r"^\[[\d,]+ / [\d,]+\] ")


def filter_build_output(lines, write, interval=60.0, clock=None):
    """Keep errors and Bazel messages; throttle progress lines.

    Warnings on this build run to megabytes and can take the runner down with
    them, so warnings and their quoted source lines are dropped.
    """
    import time

    clock = clock or time.monotonic
    quiet = False
    last_progress = None
    for line in lines:
        if _QUIET_DIAGNOSTIC.match(line):
            quiet = True
            continue
        if quiet and (line[:1] in (" ", "\t", "|") or not line.strip()):
            continue
        quiet = False
        if _PROGRESS.match(line):
            now = clock()
            if last_progress is not None and now - last_progress < interval:
                continue
            last_progress = now
        write(line)


def run_build(args, cwd=None):
    print("+ " + " ".join(map(str, args)), flush=True)
    process = subprocess.Popen(
        list(map(str, args)),
        cwd=cwd,
        text=True,
        errors="replace",
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    filter_build_output(process.stdout, lambda line: print(line, end="", flush=True))
    if process.wait() != 0:
        subprocess.run(["df", "-h", str(cwd or ".")])
        raise subprocess.CalledProcessError(process.returncode, args)


def validate_configuration(values):
    checks = {
        "TELEGRAM_API_ID": r"[1-9][0-9]{0,9}",
        "TELEGRAM_API_HASH": r"[0-9a-fA-F]{32}",
        "APPLE_TEAM_ID": r"[A-Z0-9]{10}",
        "APP_BUNDLE_ID": r"[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+",
    }
    for name, pattern in checks.items():
        if not re.fullmatch(pattern, values.get(name, "")):
            raise ValueError("Invalid format for " + name)  # Do not print its value.
    if int(values["TELEGRAM_API_ID"]) > 2147483647:
        raise ValueError("TELEGRAM_API_ID exceeds Int32")
    if values["APP_BUNDLE_ID"].lower().startswith("org.telegram"):
        raise ValueError("APP_BUNDLE_ID must not reuse Telegram's bundle identifier")
    return {
        "bundle_id": values["APP_BUNDLE_ID"],
        "api_id": values["TELEGRAM_API_ID"],
        "api_hash": values["TELEGRAM_API_HASH"],
        "team_id": values["APPLE_TEAM_ID"],
        "app_center_id": "0",
        "is_internal_build": "true",
        "is_appstore_build": "false",
        "appstore_id": "0",
        "app_specific_url_scheme": "tg",
        "premium_iap_product_id": "",
        "enable_siri": False,
        "enable_icloud": False,
        "sg_config": "",
    }


def configuration_from_file(path: Path):
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError("Cannot read configuration file " + str(path) + ": " + str(error)) from error
    if not isinstance(raw, dict):
        raise ValueError("Configuration file must contain a JSON object")
    values = {
        "TELEGRAM_API_ID": str(raw.get("api_id", "")).strip(),
        "TELEGRAM_API_HASH": str(raw.get("api_hash", "")).strip(),
        "APPLE_TEAM_ID": str(raw.get("team_id", "")).strip(),
        "APP_BUNDLE_ID": str(raw.get("bundle_id", "")).strip(),
    }
    missing = [name for name, value in values.items() if not value]
    if missing:
        raise ValueError(
            "Configuration file is missing " + ", ".join(missing) + ": " + str(path)
        )
    return validate_configuration(values)


def build_configuration(env, configuration_path: Path | None = None):
    if configuration_path is not None:
        return configuration_from_file(configuration_path)

    required = ["TELEGRAM_API_ID", "TELEGRAM_API_HASH", "APPLE_TEAM_ID", "APP_BUNDLE_ID"]
    missing = [key for key in required if not env.get(key, "").strip()]
    if missing:
        raise ValueError(
            "Missing credentials: "
            + ", ".join(missing)
            + ". Pass --configuration to read them from a JSON file instead."
        )
    values = {key: env[key].strip() for key in required}
    return validate_configuration(values)


def build_number(env):
    explicit = env.get("FEMBOYGRAM_BUILD_NUMBER", "").strip()
    if explicit:
        if not explicit.isdigit():
            raise ValueError("FEMBOYGRAM_BUILD_NUMBER must be a positive integer")
        return int(explicit)
    return 300000 + int(env.get("GITHUB_RUN_NUMBER", "1")) * 100 + int(
        env.get("GITHUB_RUN_ATTEMPT", "1")
    )


def save_manifest(path: Path, manifest):
    path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def cleanup(source: Path):
    # Source is a disposable Actions checkout. Do not remove source or user files.
    for relative in [
        "build-input/femboygram-ci-configuration.json",
        "build-input/configuration-repository/variables.bzl",
    ]:
        (source / relative).unlink(missing_ok=True)


def check_source(source: Path):
    head = run(["git", "rev-parse", "HEAD"], cwd=source, capture=True).strip()
    if head != PINNED_COMMIT:
        raise ValueError(
            "Base revision is "
            + head
            + ", expected the pinned commit "
            + PINNED_COMMIT
        )
    submodules = run(["git", "submodule", "status", "--recursive"], cwd=source, capture=True)
    if any(line.startswith(("-", "+", "U")) for line in submodules.splitlines()):
        raise ValueError("Submodules are missing or do not match their pinned revisions")
    if not (source / "Telegram" / "BUILD").is_file():
        raise ValueError("Not an AyuGram-iOS checkout: " + str(source))
    return head


def apply_overlay(source: Path, root: Path):
    sys.path.insert(0, str(root / "scripts"))
    import apply_overlay  # noqa: PLC0415 - loaded from the overlay repository

    apply_overlay.apply(source)


def locate_bazel(source: Path, versions):
    # Let the repository download and checksum its own Bazel, not brew's latest.
    sys.path.insert(0, str(source / "build-system" / "Make"))
    from BazelLocation import calculate_sha256, locate_bazel as locate  # noqa: PLC0415

    previous = Path.cwd()
    os.chdir(source)  # The upstream locator reads versions.json from cwd.
    try:
        bazel = Path(locate(str(source), None, None))
    finally:
        os.chdir(previous)
    expected_version, expected_hash = versions["bazel"].split(":", 1)
    if calculate_sha256(str(bazel)) != expected_hash:
        raise ValueError("Downloaded Bazel does not match versions.json SHA256")
    bazel_version = run([bazel, "--version"], capture=True).strip()
    if bazel_version != "bazel " + expected_version:
        raise ValueError("Wrong Bazel version: " + bazel_version)
    return bazel, bazel_version, expected_hash


def xcode_details(source: Path):
    versions = json.loads((source / "versions.json").read_text(encoding="utf-8"))
    xcode = run(["xcodebuild", "-version"], capture=True).strip()
    first_line = xcode.splitlines()[0] if xcode else ""
    actual = first_line.removeprefix("Xcode ").strip()
    required = versions.get("xcode", "")
    override = bool(required) and actual != required
    sdk = ""
    try:
        sdk = run(["xcrun", "--sdk", "iphoneos", "--show-sdk-version"], capture=True).strip()
    except subprocess.CalledProcessError:
        pass
    return versions, xcode, actual, required, override, sdk


def build(source: Path, ci: Path, root: Path, output: Path, env, configuration_path: Path | None = None):
    if sys.platform != "darwin":
        raise RuntimeError("The iOS build requires a macOS runner with Xcode")
    configuration = env.get("FEMBOYGRAM_CONFIGURATION", DEFAULT_CONFIGURATION)
    if configuration not in ["release_arm64", "debug_arm64"]:
        raise ValueError("Unknown device configuration: " + configuration)

    head = check_source(source)
    config = build_configuration(env, configuration_path)
    number = build_number(env)
    versions, xcode, actual_xcode, required_xcode, xcode_override, sdk = xcode_details(source)

    output.mkdir(parents=True, exist_ok=True)
    build_input = source / "build-input"
    build_input.mkdir(exist_ok=True)
    config_path = build_input / "femboygram-ci-configuration.json"
    rc_path = source / ".bazelrc"
    original_rc = rc_path.read_bytes()
    # This pinned rules_apple revision checks profile embedding independently
    # of disable_legacy_signing. Gate only that partial for unsigned CI.
    rules_path = source / "build-system/bazel-rules/rules_apple/apple/internal/ios_rules.bzl"
    original_rules = rules_path.read_bytes()
    if hashlib.sha256(original_rules).hexdigest() != RULES_APPLE_SHA256:
        raise ValueError("Unexpected rules_apple iOS rules revision")

    manifest = {
        "product": PRODUCT,
        "base_repository": BASE_REPOSITORY,
        "base_branch": BASE_BRANCH,
        "base_commit": head,
        "base_pinned_commit": PINNED_COMMIT,
        "configuration": configuration,
        "signing": "ad-hoc with app group entitlements; requires re-signing to install",
        "xcode": xcode,
        "xcode_actual": actual_xcode,
        "xcode_required": required_xcode,
        "xcode_override": xcode_override,
        "iphoneos_sdk": sdk,
        "versions": versions,
        "build_number": number,
        "features": [
            "Femboygram AI (DeepSeek and OpenAI-compatible endpoints)",
            "Chat TL;DR (/tldr)",
            "JavaScript plugin engine",
            "Visual Stars/TON wallet and gift showcase",
            "Femboygram Pink/Neon settings theme",
        ],
        "status": "running",
    }
    manifest_path = output / "build-manifest.json"
    save_manifest(manifest_path, manifest)

    try:
        apply_overlay(source, root)

        rules_text = original_rules.decode("utf-8")
        profile_guard = (
            "    if platform_prerequisites.platform.is_device:\n"
            "        processor_partials.append(\n"
            "            partials.provisioning_profile_partial("
        )
        if profile_guard not in rules_text:
            raise ValueError("Pinned rules_apple profile guard changed")
        rules_text = rules_text.replace(
            profile_guard,
            profile_guard.replace(
                "platform.is_device:", 'platform.is_device and "disable_legacy_signing" not in features:'
            ),
        )
        rules_path.write_text(rules_text, encoding="utf-8")

        config_path.write_text(json.dumps(config), encoding="utf-8")
        config_path.chmod(0o600)

        # .bazelrc applies to BOTH project generation and the full Bazel build.
        # disable_legacy_signing is supported by the pinned rules_apple submodule.
        # Do not disable extensions: preserve the client's application functionality.
        rc_path.write_bytes(
            original_rc
            + b"\n# Temporary Femboygram unsigned CI settings\n"
            # Make.py clears PATH before invoking Bazel. Genrules need Homebrew's
            # ccache for TDLib's CMake launchers.
            b"build --action_env=PATH=/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin\n"
            b"build --//Telegram:disableProvisioningProfiles=true\n"
            b"build --features=disable_legacy_signing\n"
            b"build --jobs=2\n"
            b"build --worker_max_instances=SwiftCompile=1\n"
            # A module with many warnings can exceed Bazel's 1 MB output cap,
            # which hides its compile errors from the log.
            b"build --experimental_ui_max_stdouterr_bytes=-1\n"
            # Each new Xcode adds warnings, and with -warnings-as-errors one
            # module failing hides the errors of every module above it.
            b"build --@build_bazel_rules_swift//swift:copt=-no-warnings-as-errors\n"
        )

        bazel, bazel_version, bazel_hash = locate_bazel(source, versions)
        manifest["bazel"] = bazel_version
        manifest["bazel_sha256"] = bazel_hash

        make = [sys.executable, "-u", "build-system/Make/Make.py", "--bazel=" + str(bazel)]
        cache = env.get("FEMBOYGRAM_BAZEL_CACHE", "").strip()
        if cache:
            make.append("--cacheDir=" + cache)

        common = [
            "--configurationPath=" + str(config_path),
            "--xcodeManagedCodesigning",
            "--buildNumber=" + str(number),
        ]
        if xcode_override:
            common.append("--overrideXcodeVersion")

        from check_overlay import check_overlay  # noqa: PLC0415

        check_overlay(root=root, source=source)
        run(make + ["generateProject"] + common + ["--disableProvisioningProfiles"], cwd=source)
        if not (source / "Telegram/Swiftgram.xcodeproj").is_dir():
            raise ValueError("Make.py did not generate Telegram/Swiftgram.xcodeproj")
        run_build(
            make
            + ["build", "--continueOnError"]
            + common
            + ["--configuration=" + configuration],
            cwd=source,
        )

        ipa = source / "bazel-bin/Telegram/Swiftgram.ipa"
        if not ipa.is_file():
            raise FileNotFoundError("Make.py succeeded but Swiftgram.ipa is missing")

        from verify_ipa import verify_ipa  # noqa: PLC0415

        manifest["app"] = verify_ipa(ipa, config["bundle_id"])

        target = output / "Femboygram-unsigned.ipa"
        shutil.copyfile(ipa, target)
        target.chmod(0o644)

        # Sideloading tools read the app group from the binaries; embed it for
        # the app and every extension.
        from femboygram_sideload import embed_sideload_entitlements  # noqa: PLC0415

        manifest["extensions"] = embed_sideload_entitlements(target, config["team_id"])
        manifest["app"] = verify_ipa(target, config["bundle_id"])
        manifest.update(
            ipa=target.name,
            sha256=hashlib.sha256(target.read_bytes()).hexdigest(),
        )
        print("Verified device IPA: " + target.name, flush=True)
        manifest["status"] = "success"
    except BaseException as error:
        manifest["status"] = "failed"
        # Avoid serializing arbitrary tool output that might contain credentials.
        manifest["failure_type"] = type(error).__name__
        raise
    finally:
        rules_path.write_bytes(original_rules)
        rc_path.write_bytes(original_rc)
        cleanup(source)
        save_manifest(manifest_path, manifest)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True, help="clean AyuGram-iOS checkout")
    parser.add_argument("--ci", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent)
    parser.add_argument("--output", type=Path, default=Path("artifacts"))
    parser.add_argument(
        "--configuration",
        type=Path,
        default=None,
        help="JSON file with api_id/api_hash/team_id/bundle_id (for local builds)",
    )
    parser.add_argument("--cleanup-only", action="store_true")
    args = parser.parse_args()
    source = args.source.resolve()
    if args.cleanup_only:
        cleanup(source)
        return 0
    build(
        source,
        args.ci.resolve(),
        args.root.resolve(),
        args.output.resolve(),
        os.environ,
        args.configuration.resolve() if args.configuration else None,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
