import plistlib
import tempfile
import unittest
import zipfile
from pathlib import Path

from build_personal import APP, BUNDLE_ID, EXTENSION, NAME, package


class PersonalIPATests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.app = Path(tmp.name) / APP
        self.output = Path(tmp.name) / "out" / "Indo-Personal.ipa"
        self.app.mkdir()
        self.info = dict(CFBundleIdentifier="com.yangzhiyuan.travelcompanion",
                         CFBundleDisplayName="yunnn", CFBundleExecutable="TravelCompanion",
                         CFBundleSupportedPlatforms=["iPhoneOS"], CFBundlePackageType="APPL",
                         CFBundleURLTypes=[dict(CFBundleURLSchemes=["travelcompanion"])],
                         MinimumOSVersion="26.0", CFBundleVersion="184")
        self.write_info()
        binary = self.app / "TravelCompanion"
        binary.write_bytes(b"fixture")
        binary.chmod(0o755)
        self.extension = self.app / EXTENSION
        self.extension.mkdir(parents=True)
        (self.extension / "Info.plist").write_bytes(plistlib.dumps({
            "CFBundleExecutable": "Share", "CFBundleSupportedPlatforms": ["iPhoneOS"],
            "NSExtension": {"NSExtensionPointIdentifier": "com.apple.share-services"}
        }))
        (self.extension / "Share").write_bytes(b"fixture")
        (self.extension / "Share").chmod(0o755)

    def write_info(self):
        (self.app / "Info.plist").write_bytes(plistlib.dumps(self.info))

    def test_personal_package_preserves_resources_and_original(self):
        labels = self.app / "en.lproj" / "InfoPlist.strings"
        labels.parent.mkdir()
        labels.write_bytes(plistlib.dumps(dict(CFBundleDisplayName="yunnn",
                                              NSCameraUsageDescription="Scan"),
                                         fmt=plistlib.FMT_BINARY))
        excluded = [EXTENSION + "/embedded.mobileprovision", "_CodeSignature/CodeResources",
                    "embedded.mobileprovision", "Frameworks/MapLibre.framework/_CodeSignature/x"]
        framework = "Frameworks/MapLibre.framework/MapLibre"
        for item in excluded + [framework]:
            path = self.app / item
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_bytes(b"fixture")
        package(self.app, self.output)
        prefix = f"Payload/{APP}/"
        with zipfile.ZipFile(self.output) as ipa:
            self.assertEqual(set(ipa.namelist()), {prefix + name for name in (
                "Info.plist", "TravelCompanion", "en.lproj/InfoPlist.strings", framework,
                EXTENSION + "/Share", EXTENSION + "/Info.plist")})
            ext = plistlib.loads(ipa.read(prefix + EXTENSION + "/Info.plist"))
            self.assertEqual(ext["CFBundleIdentifier"], BUNDLE_ID + ".share")
            info = plistlib.loads(ipa.read(prefix + "Info.plist"))
            self.assertEqual(info["CFBundleIdentifier"], BUNDLE_ID)
            self.assertNotEqual(BUNDLE_ID, self.info["CFBundleIdentifier"])
            self.assertNotIn("CFBundleURLTypes", info)
            self.assertEqual(info["CFBundleDisplayName"], NAME)
            self.assertEqual(info["MinimumOSVersion"], "26.0")
            saved = plistlib.loads(ipa.read(prefix + "en.lproj/InfoPlist.strings"))
            self.assertEqual(saved, dict(CFBundleDisplayName=NAME, NSCameraUsageDescription="Scan"))
        self.assertEqual(plistlib.loads((self.app / "Info.plist").read_bytes()), self.info)
        self.assertTrue(all((self.app / item).exists() for item in excluded))

    def test_reject_simulator(self):
        self.info["CFBundleSupportedPlatforms"] = ["iPhoneSimulator"]
        self.write_info()
        with self.assertRaises(ValueError):
            package(self.app, self.output)
        self.assertFalse(self.output.exists())

    def test_reject_missing_executable(self):
        (self.app / "TravelCompanion").unlink()
        with self.assertRaises(ValueError):
            package(self.app, self.output)
        self.assertFalse(self.output.exists())

    def test_reject_missing_share_extension(self):
        (self.extension / "Info.plist").unlink()
        with self.assertRaises(ValueError):
            package(self.app, self.output)
        self.assertFalse(self.output.exists())

    def test_reject_empty_executable(self):
        (self.app / "TravelCompanion").write_bytes(b"")
        with self.assertRaises(ValueError):
            package(self.app, self.output)
        self.assertFalse(self.output.exists())
