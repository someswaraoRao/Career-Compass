"""
roadmap.py
==========
RoadmapGenerator: builds a 3-stage learning roadmap for a chosen career,
looks up learning resources for any skill the user is missing, and can
export the roadmap to a text file under roadmaps/.

Design decision:
    Roadmaps are generated dynamically from the career's required_skills
    list rather than being hand-authored per career, since the CSV
    dataset is data-driven and may grow. A simple heuristic buckets
    skills into Beginner / Intermediate / Advanced stages using a
    small keyword-based difficulty map, with a generic fallback so any
    unknown skill still gets placed. Learning resources are read once
    and cached from resources/learning_resources.json.
"""

from __future__ import annotations
import os
from datetime import datetime
from typing import Dict, List, Optional

from src.config import Config
from src.models import Career
from src.utils import read_json
from src.logger import LoggerManager


class RoadmapGenerator:
    """Builds career roadmaps and resolves learning resources for skills."""

    # Skills commonly considered foundational vs advanced -- used to order
    # a career's own required_skills into logical learning stages.
    _ADVANCED_HINTS = (
        "aws", "azure", "docker", "kubernetes", "deployment", "deep learning",
        "machine learning", "security", "cryptography", "blockchain",
        "microservices", "system design", "ci/cd",
    )
    _INTERMEDIATE_HINTS = (
        "sql", "git", "oop", "rest", "api", "framework", "react", "node",
        "testing", "database", "networking", "statistics",
    )

    def __init__(self, resources_path: str = Config.LEARNING_RESOURCES_PATH):
        self._logger = LoggerManager()
        self._resources_path = resources_path
        self._resources_cache: Optional[Dict[str, dict]] = None

    # ------------------------------------------------------------------
    # Roadmap generation
    # ------------------------------------------------------------------
    def generate_roadmap(self, career: Career) -> List[dict]:
        """
        Returns a list of stage dicts:
            [{"stage_name": "Stage 1: Foundations", "stage_order": 1, "topics": [...]}, ...]
        """
        beginner, intermediate, advanced = [], [], []
        for skill in career.required_skills:
            bucket = self._classify_skill(skill)
            if bucket == "advanced":
                advanced.append(skill)
            elif bucket == "intermediate":
                intermediate.append(skill)
            else:
                beginner.append(skill)

        stages = [
            {
                "stage_name": "Stage 1: Foundations",
                "stage_order": 1,
                "topics": beginner or ["Core concepts and terminology"],
            },
            {
                "stage_name": "Stage 2: Core Skills & Projects",
                "stage_order": 2,
                "topics": (intermediate or ["Build 2-3 hands-on mini projects"]),
            },
            {
                "stage_name": "Stage 3: Advanced Topics & Career Readiness",
                "stage_order": 3,
                "topics": (advanced or ["Deployment", "Interview Preparation", "Soft Skills"])
                + ["Interview Preparation", "Certifications", "Soft Skills"],
            },
        ]
        self._logger.log_roadmap_generation("(pending user)", career.name)
        return stages

    @classmethod
    def _classify_skill(cls, skill: str) -> str:
        lowered = skill.lower()
        if any(hint in lowered for hint in cls._ADVANCED_HINTS):
            return "advanced"
        if any(hint in lowered for hint in cls._INTERMEDIATE_HINTS):
            return "intermediate"
        return "beginner"

    # ------------------------------------------------------------------
    # Learning resource lookup
    # ------------------------------------------------------------------
    def _load_resources(self) -> Dict[str, dict]:
        if self._resources_cache is None:
            try:
                self._resources_cache = read_json(self._resources_path)
            except (FileNotFoundError, ValueError) as exc:
                self._logger.error(f"Could not load learning resources: {exc}")
                self._resources_cache = {}
        return self._resources_cache

    def get_resources_for_skill(self, skill: str) -> dict:
        resources = self._load_resources()
        if skill in resources:
            return resources[skill]
        # Case-insensitive fallback lookup
        for key, value in resources.items():
            if key.lower() == skill.lower():
                return value
        return resources.get("_default", {})

    def get_resources_for_missing_skills(self, missing_skills: List[str]) -> Dict[str, dict]:
        """Given a list of missing skills, return {skill: resource_dict}."""
        return {skill: self.get_resources_for_skill(skill) for skill in missing_skills}

    # ------------------------------------------------------------------
    # File export
    # ------------------------------------------------------------------
    def export_roadmap_to_file(self, career: Career, stages: List[dict], user_name: str = "user") -> str:
        """
        Writes a plain-text roadmap for `career` to roadmaps/ and returns the
        file path. Kept separate from generate_roadmap() so callers that only
        need in-memory data (e.g. the UI) aren't forced to touch disk.
        """
        Config.ensure_directories()
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_career = "".join(c if c.isalnum() else "_" for c in career.name.strip())
        safe_user = "".join(c if c.isalnum() else "_" for c in user_name.strip()) or "user"
        filename = f"roadmap_{safe_user}_{safe_career}_{timestamp}.txt"
        path = os.path.join(Config.ROADMAP_DIR, filename)

        lines = [f"CAREER ROADMAP: {career.name}", "=" * 60, ""]
        for stage in stages:
            lines.append(stage["stage_name"])
            for topic in stage["topics"]:
                lines.append(f"  - {topic}")
            lines.append("")

        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))

        self._logger.log_roadmap_generation(user_name, career.name)
        return path
