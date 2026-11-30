import copy
import json
import os
import unittest
from pathlib import Path

os.environ.setdefault("TECH_SIGNAL_DATE", "2026-11-30")

from scripts.tech_signal import validate_archive  # noqa: E402


class ArchiveValidationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.archive = json.loads(Path("public/editions.json").read_text(encoding="utf-8"))

    def test_current_archive_is_valid(self):
        result = validate_archive(self.archive, require_today=True)
        self.assertEqual(result[0]["date"], "2026-11-30")

    def test_rejects_credential_bearing_source(self):
        archive = copy.deepcopy(self.archive)
        archive[0]["stories"][0]["sources"][0]["url"] = "https://user:secret@example.com/report"
        with self.assertRaisesRegex(ValueError, "credentials"):
            validate_archive(archive)

    def test_rejects_duplicate_editions(self):
        archive = copy.deepcopy(self.archive)
        archive.append(copy.deepcopy(archive[0]))
        with self.assertRaisesRegex(ValueError, "Duplicate edition"):
            validate_archive(archive)

    def test_rejects_missing_story_field(self):
        archive = copy.deepcopy(self.archive)
        del archive[0]["stories"][0]["body"]
        with self.assertRaisesRegex(ValueError, "missing body"):
            validate_archive(archive)


if __name__ == "__main__":
    unittest.main()
