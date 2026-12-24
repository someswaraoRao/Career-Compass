"""Unit tests for resume_parser.py -- extraction against sample_resume.txt."""

import os
import unittest

from src.resume_parser import ResumeParser, ResumeParseError

SAMPLE_RESUME_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "sample", "sample_resume.txt")


class TestResumeParser(unittest.TestCase):
    def setUp(self):
        self.parser = ResumeParser()

    def test_missing_file_raises(self):
        with self.assertRaises(ResumeParseError):
            self.parser.parse("does_not_exist.txt")

    def test_unsupported_extension_raises(self):
        with self.assertRaises(ResumeParseError):
            self.parser.parse(__file__)  # a .py file

    def test_parses_sample_resume_email_and_phone(self):
        parsed = self.parser.parse(SAMPLE_RESUME_PATH)
        self.assertEqual(parsed.email, "ananya.sharma@example.com")
        self.assertEqual(parsed.phone, "9876543210")

    def test_parses_sample_resume_name(self):
        parsed = self.parser.parse(SAMPLE_RESUME_PATH)
        self.assertIn("Ananya", parsed.name)

    def test_parses_sample_resume_skills(self):
        parsed = self.parser.parse(SAMPLE_RESUME_PATH)
        self.assertIn("Python", parsed.skills)
        self.assertIn("SQL", parsed.skills)
        self.assertIn("Machine Learning", parsed.skills)

    def test_parses_sample_resume_education(self):
        parsed = self.parser.parse(SAMPLE_RESUME_PATH)
        self.assertEqual(parsed.education, "Bachelor")

    def test_parses_sample_resume_experience(self):
        parsed = self.parser.parse(SAMPLE_RESUME_PATH)
        self.assertEqual(parsed.experience, 2.0)

    def test_to_profile_dict_shape(self):
        parsed = self.parser.parse(SAMPLE_RESUME_PATH)
        profile = parsed.to_profile_dict()
        for key in ("name", "email", "phone", "skills", "interests"):
            self.assertIn(key, profile)


if __name__ == "__main__":
    unittest.main()
