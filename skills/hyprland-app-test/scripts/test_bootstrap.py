"""Unit tests for bootstrap.py. Run with: python3 -I -B -m unittest discover -s scripts -p test_bootstrap.py

These tests use a throwaway cache and never build or install anything.
"""

import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

# Point the cache at a temp directory before the module reads it at import time.
_SCRATCH = tempfile.mkdtemp(prefix="hat-test-")
os.environ["HYPRLAND_APP_TEST_CACHE"] = str(Path(_SCRATCH) / "cache")
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bootstrap  # noqa: E402


def tearDownModule():
    shutil.rmtree(_SCRATCH, ignore_errors=True)


class CacheLocation(unittest.TestCase):
    def test_default_is_under_home(self):
        saved = os.environ.pop("HYPRLAND_APP_TEST_CACHE", None)
        try:
            self.assertEqual(bootstrap.cache_dir(), Path.home() / ".cache/hyprland-app-test/v1")
        finally:
            if saved is not None:
                os.environ["HYPRLAND_APP_TEST_CACHE"] = saved

    def test_env_override_is_made_absolute(self):
        saved = os.environ.get("HYPRLAND_APP_TEST_CACHE")
        os.environ["HYPRLAND_APP_TEST_CACHE"] = "relative/cache"
        try:
            self.assertTrue(bootstrap.cache_dir().is_absolute())
        finally:
            os.environ["HYPRLAND_APP_TEST_CACHE"] = saved


class VersionGuard(unittest.TestCase):
    def test_qualified_version_passes(self):
        bootstrap.check_version("0.56.2")

    def test_other_version_is_refused_with_a_clear_message(self):
        with self.assertRaises(bootstrap.Failure) as raised:
            bootstrap.check_version("0.57.0")
        self.assertIn("0.57.0", str(raised.exception))
        self.assertIn("0.56.2", str(raised.exception))


class PluginKey(unittest.TestCase):
    def setUp(self):
        self.source = Path(tempfile.mkdtemp(prefix="plugin-src-"))
        for name in ("CMakeLists.txt", "README.md", "LICENSE.md"):
            (self.source / name).write_text(name)
        for directory in ("src", "cmake", "include"):
            (self.source / directory).mkdir()
        (self.source / "src/a.cpp").write_text("int a;")
        self.saved = bootstrap.PLUGIN_SOURCE
        bootstrap.PLUGIN_SOURCE = self.source

    def tearDown(self):
        bootstrap.PLUGIN_SOURCE = self.saved
        shutil.rmtree(self.source, ignore_errors=True)

    def test_source_change_changes_key(self):
        before = bootstrap.plugin_key("0.56.2", "g++ 15")
        (self.source / "src/a.cpp").write_text("int b;")
        self.assertNotEqual(before, bootstrap.plugin_key("0.56.2", "g++ 15"))

    def test_readme_change_keeps_key(self):
        before = bootstrap.plugin_key("0.56.2", "g++ 15")
        (self.source / "README.md").write_text("edited")
        self.assertEqual(before, bootstrap.plugin_key("0.56.2", "g++ 15"))

    def test_version_and_compiler_change_key(self):
        before = bootstrap.plugin_key("0.56.2", "g++ 15")
        self.assertNotEqual(before, bootstrap.plugin_key("0.56.3", "g++ 15"))
        self.assertNotEqual(before, bootstrap.plugin_key("0.56.2", "g++ 14"))


class Publishing(unittest.TestCase):
    def test_copy_leaves_source_in_place(self):
        root = Path(tempfile.mkdtemp(prefix="publish-"))
        try:
            source = root / "seed"
            (source / "usr").mkdir(parents=True)
            (source / "usr/file").write_text("x")
            saved = bootstrap.CACHE
            bootstrap.CACHE = root
            try:
                bootstrap.publish(source, root / "target", copy=True)
            finally:
                bootstrap.CACHE = saved
            self.assertEqual((root / "target/usr/file").read_text(), "x")
            self.assertEqual((source / "usr/file").read_text(), "x")
        finally:
            shutil.rmtree(root, ignore_errors=True)


class CommandRunning(unittest.TestCase):
    def test_failure_is_a_clear_error_not_a_traceback(self):
        with self.assertRaises(bootstrap.Failure):
            bootstrap.command_output([sys.executable, "-c", "import sys; sys.exit(3)"])

    def test_missing_program_is_a_clear_error(self):
        with self.assertRaises(bootstrap.Failure):
            bootstrap.command_output(["/nonexistent/program-for-test"])

    def test_arguments_are_not_shell_parsed(self):
        out = bootstrap.command_output([sys.executable, "-c", "import sys; print(sys.argv[1])", "a; echo injected"])
        self.assertEqual(out.strip(), "a; echo injected")


if __name__ == "__main__":
    unittest.main()
