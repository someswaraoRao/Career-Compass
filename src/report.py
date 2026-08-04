"""
report.py
=========
ReportGenerator: assembles a full career-analysis report for a user
(profile, top recommendations, skill gaps, resources, roadmap) and
writes it to disk as both TXT and JSON.

Design decision:
    The report content is built once as a plain Python dict
    (`_build_report_data`), then two independent renderers
    (`_render_txt`, and `json.dump`) consume that same dict. This avoids
    duplicating "what goes into the report" logic across formats --
    only the presentation differs.
"""

from __future__ import annotations
import json
import os
from datetime import datetime
from typing import Dict, List, Optional

from src.config import Config
from src.models import User, Career
from src.recommendation import RecommendationResult
from src.roadmap import RoadmapGenerator
from src.utils import write_json
from src.logger import LoggerManager


class ReportGenerator:
    """Builds and persists career analysis reports in TXT and JSON formats."""

    def __init__(self, roadmap_generator: Optional[RoadmapGenerator] = None):
        self._logger = LoggerManager()
        self._roadmap_generator = roadmap_generator or RoadmapGenerator()
        Config.ensure_directories()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def generate_report(
        self,
        user: User,
        recommendations: List[RecommendationResult],
        selected_career: Optional[Career] = None,
        roadmap_stages: Optional[List[dict]] = None,
    ) -> Dict[str, str]:
        """
        Builds the report and writes it to reports/ as both .txt and .json.
        Returns {'txt_path': ..., 'json_path': ...}
        """
        data = self._build_report_data(user, recommendations, selected_career, roadmap_stages)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_name = "".join(c if c.isalnum() else "_" for c in user.name.strip()) or "user"
        base_filename = f"career_report_{safe_name}_{timestamp}"

        txt_path = os.path.join(Config.REPORT_DIR, f"{base_filename}.txt")
        json_path = os.path.join(Config.REPORT_DIR, f"{base_filename}.json")

        try:
            with open(txt_path, "w", encoding="utf-8") as f:
                f.write(self._render_txt(data))
            write_json(json_path, data)
        except OSError as exc:
            self._logger.error(f"Failed to write report files: {exc}")
            raise

        self._logger.log_report_generation(user.email, txt_path)
        return {"txt_path": txt_path, "json_path": json_path}

    # ------------------------------------------------------------------
    # Data assembly
    # ------------------------------------------------------------------
    def _build_report_data(
        self,
        user: User,
        recommendations: List[RecommendationResult],
        selected_career: Optional[Career],
        roadmap_stages: Optional[List[dict]],
    ) -> dict:
        data = {
            "generated_at": datetime.now().isoformat(timespec="seconds"),
            "user_profile": user.to_dict(),
            "top_recommendations": [r.to_dict() for r in recommendations],
        }

        if selected_career is not None:
            selected_result = next(
                (r for r in recommendations if r.career.name == selected_career.name), None
            )
            missing_skills = selected_result.missing_skills if selected_result else []

            data["selected_career"] = selected_career.to_dict()
            data["learning_resources"] = self._roadmap_generator.get_resources_for_missing_skills(
                missing_skills
            )
            data["roadmap"] = roadmap_stages or self._roadmap_generator.generate_roadmap(selected_career)

        return data

    # ------------------------------------------------------------------
    # TXT rendering
    # ------------------------------------------------------------------
    @staticmethod
    def _render_txt(data: dict) -> str:
        lines: List[str] = []
        line = lines.append

        line("=" * 70)
        line(f"{Config.APP_NAME.upper()} -- CAREER ANALYSIS REPORT")
        line("=" * 70)
        line(f"Generated: {data['generated_at']}")
        line("")

        profile = data["user_profile"]
        line("-" * 70)
        line("USER PROFILE")
        line("-" * 70)
        line(f"Name              : {profile['name']}")
        line(f"Email             : {profile['email']}")
        line(f"Phone             : {profile['phone']}")
        line(f"Age               : {profile['age']}")
        line(f"Education         : {profile['education']} ({profile['degree']})")
        line(f"College           : {profile['college']}")
        line(f"Graduation Year   : {profile['graduation_year']}")
        line(f"Experience (yrs)  : {profile['experience']}")
        line(f"Skills            : {', '.join(profile['skills']) or 'None'}")
        line(f"Interests         : {', '.join(profile['interests']) or 'None'}")
        line(f"Preferred Industry: {profile['preferred_industry']}")
        line(f"Career Goal       : {profile['career_goal']}")
        line(f"Location          : {profile['location']}")
        line("")

        line("-" * 70)
        line(f"TOP {len(data['top_recommendations'])} RECOMMENDED CAREERS")
        line("-" * 70)
        for idx, rec in enumerate(data["top_recommendations"], start=1):
            line(f"\n{idx}. {rec['career_name']}  --  Compatibility: {rec['compatibility']}%")
            line(f"   Category         : {rec['category']}")
            line(f"   Matched Skills   : {', '.join(rec['matched_skills']) or 'None'}")
            line(f"   Missing Skills   : {', '.join(rec['missing_skills']) or 'None'}")
            line(f"   Required Skills  : {', '.join(rec['required_skills'])}")
            line(f"   Avg. Salary      : {rec['average_salary']}")
            line(f"   Future Demand    : {rec['future_demand']}")
            line(f"   Difficulty       : {rec['difficulty']}")
            line(f"   Reasons          :")
            for reason in rec["reasons"]:
                line(f"     - {reason}")

        if "selected_career" in data:
            line("")
            line("-" * 70)
            line(f"DETAILED ANALYSIS: {data['selected_career']['name']}")
            line("-" * 70)
            line(data["selected_career"]["description"])
            line("")
            line("Learning Resources for Missing Skills:")
            for skill, resources in data.get("learning_resources", {}).items():
                line(f"\n  * {skill}")
                for key, value in resources.items():
                    label = key.replace("_", " ").title()
                    if isinstance(value, list):
                        value = ", ".join(value)
                    line(f"      {label}: {value}")

            line("")
            line("Career Roadmap:")
            for stage in data.get("roadmap", []):
                line(f"\n  {stage['stage_name']}")
                for topic in stage["topics"]:
                    line(f"    - {topic}")

        line("")
        line("=" * 70)
        line("END OF REPORT")
        line("=" * 70)
        return "\n".join(lines)
