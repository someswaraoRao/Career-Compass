"""
config.py
=========
Centralised, single-source-of-truth configuration for Career Compass.

Design decision:
    All paths, weights and constants live here so that no other module
    hard-codes a magic string/number. This keeps the project easy to
    reconfigure (e.g. changing scoring weights or moving a data file)
    without touching business logic.
"""

from __future__ import annotations
import os
from typing import Dict


class Config:
    """Static application configuration (acts as a namespace, not instantiated)."""

    # ---------------------------------------------------------------
    # Base paths
    # ---------------------------------------------------------------
    BASE_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

    DATABASE_DIR: str = os.path.join(BASE_DIR, "database")
    ROADMAP_DIR: str = os.path.join(BASE_DIR, "roadmaps")
    REPORT_DIR: str = os.path.join(BASE_DIR, "reports")
    LOG_DIR: str = os.path.join(BASE_DIR, "logs")
    ASSET_DIR: str = os.path.join(BASE_DIR, "assets")
    RESOURCES_DIR: str = os.path.join(BASE_DIR, "resources")
    RESUME_DIR: str = os.path.join(BASE_DIR, "resumes")

    SCHEMA_PATH: str = os.path.join(DATABASE_DIR, "schema.sql")
    CAREERS_CSV_PATH: str = os.path.join(DATABASE_DIR, "careers.csv")

    # ---------------------------------------------------------------
    # MySQL connection settings
    # ---------------------------------------------------------------
    # All values can be overridden with environment variables so the
    # same code works in dev, CI, and production without edits.
    DB_HOST: str = os.environ.get("CAREER_COMPASS_DB_HOST", "localhost")
    DB_PORT: int = int(os.environ.get("CAREER_COMPASS_DB_PORT", "3306"))
    DB_USER: str = os.environ.get("CAREER_COMPASS_DB_USER", "root")
    DB_PASSWORD: str = os.environ.get("CAREER_COMPASS_DB_PASSWORD", "admin")
    DB_NAME: str = os.environ.get("CAREER_COMPASS_DB_NAME", "career_compass")

    LEARNING_RESOURCES_PATH: str = os.path.join(RESOURCES_DIR, "learning_resources.json")
    SKILLS_JSON_PATH: str = os.path.join(RESOURCES_DIR, "skills.json")
    INTERESTS_JSON_PATH: str = os.path.join(RESOURCES_DIR, "interests.json")

    LOG_FILE_PATH: str = os.path.join(LOG_DIR, "career_compass.log")

    # ---------------------------------------------------------------
    # Resume parsing
    # ---------------------------------------------------------------
    ALLOWED_RESUME_EXTENSIONS = (".txt", ".pdf")

    # ---------------------------------------------------------------
    # Recommendation engine weights (must sum to 1.0)
    # ---------------------------------------------------------------
    WEIGHTS: Dict[str, float] = {
        "skills": 0.50,
        "interests": 0.20,
        "education": 0.15,
        "experience": 0.10,
        "career_goal": 0.05,
    }

    TOP_N_RECOMMENDATIONS: int = 10

    # ---------------------------------------------------------------
    # Validation rules
    # ---------------------------------------------------------------
    EMAIL_REGEX: str = r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$"
    PHONE_REGEX: str = r"^[6-9]\d{9}$"                # 10-digit mobile numbers
    NAME_REGEX: str = r"^[A-Za-z][A-Za-z\s.'-]{1,49}$"
    MIN_AGE: int = 14
    MAX_AGE: int = 80

    # ---------------------------------------------------------------
    # Education level ranking (used for compatibility scoring)
    # ---------------------------------------------------------------
    EDUCATION_LEVELS: Dict[str, int] = {
        "high school": 1,
        "diploma": 2,
        "undergraduate": 3,
        "bachelor": 3,
        "graduate": 4,
        "postgraduate": 4,
        "master": 4,
        "phd": 5,
        "doctorate": 5,
    }

    # ---------------------------------------------------------------
    # Misc
    # ---------------------------------------------------------------
    APP_NAME: str = "Career Compass"
    APP_VERSION: str = "2.0.0"

    @classmethod
    def ensure_directories(cls) -> None:
        """Create all required directories if they do not already exist."""
        for directory in (
            cls.DATABASE_DIR,
            cls.ROADMAP_DIR,
            cls.REPORT_DIR,
            cls.LOG_DIR,
            cls.ASSET_DIR,
            cls.RESOURCES_DIR,
            cls.RESUME_DIR,
        ):
            os.makedirs(directory, exist_ok=True)
