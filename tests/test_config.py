"""Unit tests for config.py -- paths and constants stay consistent."""

import os
import unittest

from src.config import Config


class TestConfig(unittest.TestCase):
    def test_weights_sum_to_one(self):
        total = sum(Config.WEIGHTS.values())
        self.assertAlmostEqual(total, 1.0, places=6)

    def test_paths_are_under_base_dir(self):
        for path in (
            Config.DATABASE_DIR, Config.ROADMAP_DIR, Config.REPORT_DIR,
            Config.LOG_DIR, Config.ASSET_DIR, Config.RESOURCES_DIR, Config.RESUME_DIR,
        ):
            self.assertTrue(path.startswith(Config.BASE_DIR))

    def test_ensure_directories_creates_all(self):
        Config.ensure_directories()
        for path in (
            Config.DATABASE_DIR, Config.ROADMAP_DIR, Config.REPORT_DIR,
            Config.LOG_DIR, Config.ASSET_DIR, Config.RESOURCES_DIR, Config.RESUME_DIR,
        ):
            self.assertTrue(os.path.isdir(path))

    def test_allowed_resume_extensions(self):
        self.assertIn(".txt", Config.ALLOWED_RESUME_EXTENSIONS)
        self.assertIn(".pdf", Config.ALLOWED_RESUME_EXTENSIONS)


if __name__ == "__main__":
    unittest.main()
