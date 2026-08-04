"""Unit tests for models.py -- User and Career domain classes."""

import unittest

from src.models import User, Career


class TestUser(unittest.TestCase):
    def _make_user(self, **overrides):
        defaults = dict(
            name="Ananya Sharma", email="ananya@example.com", phone="9876543210",
            age=22, gender="Female", education="Bachelor", degree="B.Tech",
            college="IIT", graduation_year=2023, experience=1.0,
            skills=["Python", "SQL"], interests=["Data"],
        )
        defaults.update(overrides)
        return User(**defaults)

    def test_skills_are_trimmed_and_stored(self):
        user = self._make_user(skills=["  Python ", "SQL", ""])
        self.assertEqual(user.skills, ["Python", "SQL"])

    def test_add_skill_avoids_case_insensitive_duplicates(self):
        user = self._make_user()
        user.add_skill("python")  # already have "Python"
        self.assertEqual(len(user.skills), 2)
        user.add_skill("Docker")
        self.assertIn("Docker", user.skills)

    def test_to_dict_contains_expected_keys(self):
        user = self._make_user()
        data = user.to_dict()
        for key in ("name", "email", "skills", "interests", "career_goal"):
            self.assertIn(key, data)


class TestCareer(unittest.TestCase):
    def test_career_to_dict_roundtrip(self):
        career = Career(
            career_id=1, name="Data Scientist", category="Data & Analytics",
            description="Analyses data.", education_required="Bachelor",
            experience_required=1.0, required_skills=["Python", "SQL"],
            preferred_interests=["Data"], average_salary=1200000,
            difficulty="High", future_demand="High",
        )
        data = career.to_dict()
        self.assertEqual(data["name"], "Data Scientist")
        self.assertEqual(data["required_skills"], ["Python", "SQL"])


if __name__ == "__main__":
    unittest.main()
