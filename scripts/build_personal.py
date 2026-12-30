"""Create a device IPA for local re-signing. Never run the TestFlight pipeline."""
from pathlib import Path
import os
import plistlib
import shutil
import subprocess
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
APP = "TravelCompanion.app"
NAME = "Indo Personal"
EXTENSION = "PlugIns/TravelCompanionShareExtension.appex"
BUNDLE_ID = "com.yangzhiyuan.travelcompanion.personal"
OUTPUT = ROOT / "build" / "Indo-Personal.ipa"


def build(derived):
    subprocess.run(["xcodebuild", "-version"], check=True)
    subprocess.run([
        "xcodebuild", "-project", "TravelCompanion.xcodeproj",
        "-scheme", "TravelCompanion", "-configuration", "Release",
        "-destination", "generic/platform=iOS", "-sdk", "iphoneos",
        "-derivedDataPath", str(derived), "-disableAutomaticPackageResolution",
        "CODE_SIGNING_ALLOWED=NO", "CODE_SIGNING_REQUIRED=NO",
        "CODE_SIGN_IDENTITY=", "CODE_SIGN_ENTITLEMENTS=", "DEVELOPMENT_TEAM=",
        "PROVISIONING_PROFILE_SPECIFIER=", "PROVISIONING_PROFILE=",
        "SWIFT_ACTIVE_COMPILATION_CONDITIONS=$(inherited) INDO_PERSONAL",
        "build",
    ], cwd=ROOT, check=True)
    return derived / "Build" / "Products" / "Release-iphoneos" / APP


def update_strings(path, changes):
    if not path.read_bytes().startswith(b"bplist00"):
        subprocess.run(["plutil", "-convert", "binary1", str(path)], check=True)
    values = plistlib.loads(path.read_bytes())
    values.update(changes)
    path.write_bytes(plistlib.dumps(values, fmt=plistlib.FMT_BINARY))


def package(source, output):
    # Only touch the temporary product. The Xcode project, its signing
    # settings, the extension and the app used by TestFlight stay unchanged.
    info = plistlib.loads((source / "Info.plist").read_bytes())
    executable = info["CFBundleExecutable"]
    if (info.get("CFBundlePackageType") != "APPL"
            or info.get("CFBundleSupportedPlatforms") != ["iPhoneOS"]
            or not (source / executable).is_file()):
        raise ValueError("Expected a compiled iPhoneOS application")
    info["CFBundleIdentifier"] = BUNDLE_ID
    info["CFBundleDisplayName"] = NAME
    info.pop("CFBundleURLTypes", None)  # Leave the release app's deep links alone.
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        staged = Path(tmp) / "Payload" / APP
        shutil.copytree(source, staged, ignore=shutil.ignore_patterns(
            "_CodeSignature", "embedded.mobileprovision",
            "*.entitlements", "SC_Info",
        ))
        (staged / "Info.plist").write_bytes(plistlib.dumps(info, fmt=plistlib.FMT_BINARY))
        extension = staged / EXTENSION
        extension_info = extension / "Info.plist"
        if not extension_info.is_file():
            raise ValueError("Missing share extension")
        ext = plistlib.loads(extension_info.read_bytes())
        if (ext.get("NSExtension", {}).get("NSExtensionPointIdentifier") != "com.apple.share-services"
                or ext.get("CFBundleSupportedPlatforms") != ["iPhoneOS"]
                or not (extension / ext["CFBundleExecutable"]).is_file()):
            raise ValueError("Expected an iPhone share extension")
        ext["CFBundleIdentifier"] = BUNDLE_ID + ".share"
        ext["CFBundleDisplayName"] = NAME
        extension_info.write_bytes(plistlib.dumps(ext, fmt=plistlib.FMT_BINARY))
        for bundle in (staged, extension):
            for strings in bundle.glob("*.lproj/InfoPlist.strings"):
                update_strings(strings, {"CFBundleDisplayName": NAME})
        for strings in staged.glob("*.lproj/Localizable.strings"):
            english = strings.parent.name.startswith("en.")
            update_strings(strings, {
                "agent.signInHint": "Sign in or register" if english else "账号登录或注册",
                "error.signInFirst": "Sign in to see members." if english else "请先登录，再查看共享成员。",
                "settings.signInBody": (
                    "Your password is sent over HTTPS for authentication. Only the session token is saved in Keychain."
                    if english else "账号密码通过 HTTPS 提交验证，本机钥匙串仅保存会话令牌，不保存密码。"
                ),
            })
        archive = Path(tmp) / output.name
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as ipa:
            for path in sorted(staged.rglob("*")):
                if path.is_file():
                    ipa.write(path, path.relative_to(tmp).as_posix())
        with zipfile.ZipFile(archive) as ipa:
            if ipa.testzip():
                raise ValueError("Corrupt IPA")
            for path in (executable, EXTENSION + "/" + ext["CFBundleExecutable"]):
                entry = ipa.getinfo(f"Payload/{APP}/{path}")
                if not entry.file_size or (os.name == "posix" and not (entry.external_attr >> 16) & 0o111):
                    raise ValueError(f"Invalid executable: {path}")
        archive.replace(output)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="indo-derived-") as temp:
        product = build(Path(temp))
        for bundle in (product, product / EXTENSION):
            binary = bundle / plistlib.loads((bundle / "Info.plist").read_bytes())["CFBundleExecutable"]
            subprocess.run(["xcrun", "lipo", str(binary), "-verify_arch", "arm64"], check=True)
        package(product, OUTPUT)
        print(f"Unsigned IPA for local signing: {OUTPUT}")
