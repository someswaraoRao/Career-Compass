"""
recommendation.py
==================
RecommendationEngine: the core matching algorithm of Career Compass.

Design decision:
    The engine computes an independent sub-score (0-100) for each of the
    five profile dimensions (skills, interests, education, experience,
    career goal), then combines them using the weights defined in
    Config.WEIGHTS. Keeping each sub-score calculation in its own method
    makes the algorithm transparent, unit-testable, and easy to explain
    in a viva/demo -- each contributes independently to the final
    "reason for recommendation" text.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Dict, List

from src.config import Config
from src.models import User, Career
from src.utils import normalize_token
from src.logger import LoggerManager


@dataclass
class RecommendationResult:
    """Value object describing one career's match against a user."""

    career: Career
    compatibility: float
    matched_skills: List[str] = field(default_factory=list)
    missing_skills: List[str] = field(default_factory=list)
    skill_match_percent: float = 0.0
    matched_interests: List[str] = field(default_factory=list)
    sub_scores: Dict[str, float] = field(default_factory=dict)
    reasons: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "career_name": self.career.name,
            "category": self.career.category,
            "compatibility": round(self.compatibility, 2),
            "matched_skills": self.matched_skills,
            "missing_skills": self.missing_skills,
            "skill_match_percent": round(self.skill_match_percent, 2),
            "matched_interests": self.matched_interests,
            "required_skills": self.career.required_skills,
            "average_salary": self.career.average_salary,
            "future_demand": self.career.future_demand,
            "difficulty": self.career.difficulty,
            "reasons": self.reasons,
            "sub_scores": {k: round(v, 2) for k, v in self.sub_scores.items()},
        }


class RecommendationEngine:
    """Computes weighted compatibility scores between a User and all Careers."""

    def __init__(self, weights: Dict[str, float] = None):
        self._weights = weights or Config.WEIGHTS
        self._logger = LoggerManager()
        total = sum(self._weights.values())
        if abs(total - 1.0) > 1e-6:
            self._logger.warning(
                f"Recommendation weights sum to {total}, not 1.0 -- scores may exceed 100%."
            )

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def recommend(self, user: User, careers: List[Career], top_n: int = None) -> List[RecommendationResult]:
        """Score every career, sort descending, and return the top N results."""
        top_n = top_n or Config.TOP_N_RECOMMENDATIONS
        results = [self._score_career(user, career) for career in careers]
        results.sort(key=lambda r: r.compatibility, reverse=True)
        self._logger.log_recommendation(user.email, min(top_n, len(results)))
        return results[:top_n]

    def suggest_career_goal(self, skills: List[str], interests: List[str], careers: List[Career]) -> str:
        """
        Suggests a career goal (a career name) purely from skills and
        interests -- used at registration time, before the user has a
        stored profile to score against. Picks the career with the
        highest combined skill+interest overlap; falls back to the
        first career's name if nothing overlaps at all (better than
        leaving the field blank, since career_goal feeds the "career
        goal" match score for every future recommendation run).
        """
        if not careers:
            return ""

        user_skills = {normalize_token(s) for s in skills}
        user_interests = {normalize_token(i) for i in interests}

        best_career = None
        best_score = -1.0
        for career in careers:
            skill_score, _ = self._skill_score(
                user_skills, {normalize_token(s) for s in career.required_skills}
            )
            career_interests = {normalize_token(i) for i in career.preferred_interests}
            if career_interests:
                interest_score = (
                    len(user_interests & career_interests) / len(career_interests)
                ) * 100
            else:
                interest_score = 0.0
            combined = (skill_score * 0.7) + (interest_score * 0.3)
            if combined > best_score:
                best_score = combined
                best_career = career

        return best_career.name if best_career else careers[0].name

    # ------------------------------------------------------------------
    # Sub-score calculations
    # ------------------------------------------------------------------
    def _score_career(self, user: User, career: Career) -> RecommendationResult:
        user_skills = {normalize_token(s) for s in user.skills}
        career_skills = {normalize_token(s) for s in career.required_skills}

        matched = sorted(career_skills & user_skills)
        missing = sorted(career_skills - user_skills)
        skill_score, skill_match_percent = self._skill_score(user_skills, career_skills)

        interest_score, matched_interests = self._interest_score(user, career)
        education_score = self._education_score(user, career)
        experience_score = self._experience_score(user, career)
        goal_score = self._career_goal_score(user, career)

        sub_scores = {
            "skills": skill_score,
            "interests": interest_score,
            "education": education_score,
            "experience": experience_score,
            "career_goal": goal_score,
        }

        compatibility = sum(
            sub_scores[key] * self._weights.get(key, 0.0) for key in sub_scores
        )

        reasons = self._build_reasons(
            career, skill_match_percent, matched, interest_score,
            education_score, experience_score, goal_score,
        )

        # Map normalized (lowercase) matched/missing back to original casing
        skill_lookup = {normalize_token(s): s for s in career.required_skills}
        matched_display = [skill_lookup[m] for m in matched]
        missing_display = [skill_lookup[m] for m in missing]

        return RecommendationResult(
            career=career,
            compatibility=compatibility,
            matched_skills=matched_display,
            missing_skills=missing_display,
            skill_match_percent=skill_match_percent,
            matched_interests=matched_interests,
            sub_scores=sub_scores,
            reasons=reasons,
        )

    @staticmethod
    def _skill_score(user_skills: set, career_skills: set) -> tuple:
        """Returns (score_0_100, match_percent)."""
        if not career_skills:
            return 0.0, 0.0
        matched_count = len(user_skills & career_skills)
        match_percent = (matched_count / len(career_skills)) * 100
        return match_percent, match_percent

    @staticmethod
    def _interest_score(user: User, career: Career) -> tuple:
        user_interests = {normalize_token(i) for i in user.interests}
        career_interests = {normalize_token(i) for i in career.preferred_interests}
        if not career_interests:
            return 0.0, []
        matched = user_interests & career_interests
        score = (len(matched) / len(career_interests)) * 100
        lookup = {normalize_token(i): i for i in career.preferred_interests}
        matched_display = [lookup[m] for m in sorted(matched)]
        return score, matched_display

    @staticmethod
    def _education_score(user: User, career: Career) -> float:
        levels = Config.EDUCATION_LEVELS
        user_level = levels.get(user.education.strip().lower(), 0)
        required_level = levels.get(career.education_required.strip().lower(), 0)
        if required_level == 0:
            return 100.0  # no specific requirement -> full credit
        if user_level >= required_level:
            return 100.0
        if user_level == 0:
            return 0.0
        # Partial credit proportional to how close the user is
        return max(0.0, (user_level / required_level) * 100)

    @staticmethod
    def _experience_score(user: User, career: Career) -> float:
        # Defensive float() casts: MySQL DECIMAL columns come back as
        # decimal.Decimal via mysql-connector's dict cursor. database.py
        # already casts these on read, but casting again here means this
        # method can never crash with "float / Decimal" even if a future
        # caller (raw query, CSV re-import, manual DB edit) hands us a
        # Career/User built without going through database.py.
        user_experience = float(user.experience or 0)
        required = float(career.experience_required or 0)
        if required <= 0:
            return 100.0
        if user_experience >= required:
            return 100.0
        return max(0.0, (user_experience / required) * 100)

    @staticmethod
    def _career_goal_score(user: User, career: Career) -> float:
        goal = normalize_token(user.career_goal or "")
        if not goal:
            return 0.0
        haystack = normalize_token(
            f"{career.name} {career.category} {career.description}"
        )
        # Simple keyword containment check -- award full score on any overlap
        goal_words = set(goal.split())
        haystack_words = set(haystack.split())
        overlap = goal_words & haystack_words
        if not overlap:
            return 0.0
        return min(100.0, (len(overlap) / len(goal_words)) * 100)

    @staticmethod
    def _build_reasons(
        career: Career, skill_match_percent: float, matched_skills: List[str],
        interest_score: float, education_score: float, experience_score: float,
        goal_score: float,
    ) -> List[str]:
        reasons = []
        if skill_match_percent >= 70:
            reasons.append(f"Strong skill overlap ({skill_match_percent:.0f}% of required skills matched).")
        elif skill_match_percent >= 30:
            reasons.append(f"Partial skill overlap ({skill_match_percent:.0f}% of required skills matched).")
        elif matched_skills:
            reasons.append(f"A few relevant skills matched ({', '.join(matched_skills)}).")
        else:
            reasons.append("Few or no matching skills yet -- consider this a stretch goal.")

        if interest_score >= 50:
            reasons.append("Your stated interests align well with this career.")
        if education_score >= 100:
            reasons.append("Your education level meets the requirement.")
        elif education_score > 0:
            reasons.append("Your education is progressing toward the requirement.")
        if experience_score >= 100:
            reasons.append("You meet or exceed the required experience.")
        if goal_score > 0:
            reasons.append("This career aligns with your stated career goal.")
        reasons.append(f"Category: {career.category}, Future demand: {career.future_demand}.")
        return reasons
