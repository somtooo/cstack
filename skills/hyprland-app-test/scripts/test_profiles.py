"""Tests for profiles.py: disposable profiles, Chrome sandbox policy, synthetic fixtures.

Run with: python3 -I -B -m unittest discover -s scripts -p test_profiles.py
Nothing here starts an app or touches the real home directory.
"""

import json
import os
from pathlib import Path
import struct
import tempfile
import unittest
from unittest import mock

import profiles

SANDBOX_FLAGS = ("--no-sandbox", "--disable-setuid-sandbox")


class ProfileCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.runtime = self.root / "runtime"
        self.runtime.mkdir()
        self.work = self.root / "work"


class ChromeSandboxTests(ProfileCase):
    def test_chrome_profile_rejects_disabled_sandbox(self):
        for flag in SANDBOX_FLAGS:
            with self.subTest(flag=flag), self.assertRaisesRegex(ValueError, "sandbox"):
                profiles.prepare_app("chrome", ["google-chrome-stable", "--user-data-dir={profile}", flag],
                                     self.runtime, self.work)

    def test_chrome_profile_keeps_sandbox_and_substitutes_paths(self):
        command, extra = profiles.prepare_app("chrome", [
            "google-chrome-stable", "--user-data-dir={profile}", "--ozone-platform=wayland", "file://{work}/test.html",
        ], self.runtime, self.work)
        self.assertEqual(command, ["google-chrome-stable", f"--user-data-dir={self.runtime / 'profile'}",
                                   "--ozone-platform=wayland", f"file://{self.work}/test.html"])
        self.assertEqual(extra, {})

    def test_custom_command_cannot_disable_the_chrome_sandbox(self):
        # `up --command` sets kind "custom", so the chrome-only check above never runs.
        for flag in SANDBOX_FLAGS:
            with self.subTest(flag=flag), self.assertRaisesRegex(ValueError, "sandbox"):
                profiles.prepare_app("custom", ["/usr/bin/google-chrome-stable", flag], self.runtime, self.work)


class ProfileIsolationTests(ProfileCase):
    def test_zed_profile_is_disposable_and_written_inside_runtime(self):
        command, extra = profiles.prepare_app("zed", ["/bin/zed", "--user-data-dir", "{profile}", "{work}"],
                                              self.runtime, self.work)
        profile = self.runtime / "profile"
        self.assertEqual(command, ["/bin/zed", "--user-data-dir", str(profile), str(self.work)])
        settings = json.loads((profile / "config" / "settings.json").read_text())
        self.assertEqual(settings, {"session": {"trust_all_worktrees": True}, "auto_update": False,
                                    "telemetry": {"diagnostics": False, "metrics": False}})
        self.assertEqual(extra, {})

    def test_placeholders_resolve_inside_runtime(self):
        command, _ = profiles.prepare_app("custom", ["{runtime}/a", "{profile}/b", "{home}/c", "{work}/d"],
                                          self.runtime, self.work)
        self.assertEqual(command, [f"{self.runtime}/a", f"{self.runtime}/profile/b",
                                   f"{self.runtime}/home/c", f"{self.work}/d"])
        self.assertTrue((self.runtime / "profile").is_dir())

    def test_profile_setup_never_touches_the_users_home(self):
        fake_home = self.root / "fake-home"
        (fake_home / ".config").mkdir(parents=True)
        before = sorted(str(path) for path in fake_home.rglob("*"))
        with mock.patch.dict(os.environ, {"HOME": str(fake_home), "XDG_CONFIG_HOME": str(fake_home / ".config")}):
            command, _ = profiles.prepare_app("zed", ["/bin/zed", "--user-data-dir", "{profile}"],
                                              self.runtime, self.work)
            profiles.prepare_app("libreoffice", ["soffice.bin", "-env:UserInstallation=file://{profile}"],
                                 self.runtime, self.work)
        self.assertEqual(sorted(str(path) for path in fake_home.rglob("*")), before)
        self.assertNotIn(str(fake_home), " ".join(command))

    def test_libreoffice_profile_uses_wayland_and_a_disposable_installation(self):
        command, extra = profiles.prepare_app("libreoffice", [
            "/usr/lib/libreoffice/program/soffice.bin", "-env:UserInstallation=file://{profile}", "--writer",
        ], self.runtime, self.work)
        self.assertEqual(command[1], f"-env:UserInstallation=file://{self.runtime / 'profile'}")
        self.assertEqual(extra, {"SAL_USE_VCLPLUGIN": "gtk3", "GDK_BACKEND": "wayland"})

    def test_other_kinds_write_no_settings(self):
        profiles.prepare_app("foot", ["foot", "--title=x"], self.runtime, self.work)
        profiles.prepare_app("imv", ["imv", "{work}/image-a.png"], self.runtime, self.work)
        self.assertFalse((self.runtime / "profile" / "config").exists())


class FixtureTests(ProfileCase):
    def test_fixtures_are_the_expected_synthetic_files(self):
        profiles.fixtures(self.work)
        self.assertEqual(sorted(path.name for path in self.work.iterdir()),
                         ["hello.py", "image-a.png", "image-b.png", "notes.txt", "test.html"])
        html = (self.work / "test.html").read_text()
        self.assertNotRegex(html, r"https?://|<script src")  # no network fetches
        self.assertIn("Second line for Find", (self.work / "notes.txt").read_text())

    def test_images_are_valid_and_distinct_pngs(self):
        profiles.fixtures(self.work)
        first = (self.work / "image-a.png").read_bytes()
        second = (self.work / "image-b.png").read_bytes()
        for data in (first, second):
            self.assertTrue(data.startswith(b"\x89PNG\r\n\x1a\n"))
            self.assertEqual(struct.unpack(">II", data[16:24]), (960, 640))
        self.assertNotEqual(first, second)


if __name__ == "__main__":
    unittest.main()
