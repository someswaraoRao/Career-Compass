"""
logger.py
=========
LoggerManager centralises all logging for the application.

Design decision:
    A single, shared LoggerManager (implemented as a lightweight
    singleton-style wrapper around Python's `logging` module) ensures
    every module writes to the same rotating log file with a consistent
    format, instead of each module configuring its own logger ad-hoc.
"""

from __future__ import annotations
import logging
import os
from logging.handlers import RotatingFileHandler
from typing import Optional

from src.config import Config


class LoggerManager:
    """Wraps a configured `logging.Logger` instance for the whole app."""

    _instance: Optional["LoggerManager"] = None

    def __new__(cls, *args, **kwargs):
        # Singleton pattern: only one logger configuration should exist.
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self, name: str = "CareerCompass"):
        if getattr(self, "_initialized", False):
            return  # already configured (singleton)

        Config.ensure_directories()
        self._logger = logging.getLogger(name)
        self._logger.setLevel(logging.DEBUG)

        if not self._logger.handlers:
            formatter = logging.Formatter(
                fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
                datefmt="%Y-%m-%d %H:%M:%S",
            )

            file_handler = RotatingFileHandler(
                Config.LOG_FILE_PATH, maxBytes=2_000_000, backupCount=3, encoding="utf-8"
            )
            file_handler.setLevel(logging.DEBUG)
            file_handler.setFormatter(formatter)

            console_handler = logging.StreamHandler()
            console_handler.setLevel(logging.INFO)
            console_handler.setFormatter(formatter)

            self._logger.addHandler(file_handler)
            self._logger.addHandler(console_handler)

        self._initialized = True

    # ------------------------------------------------------------------
    # Public logging helpers -- one method per event category requested
    # ------------------------------------------------------------------
    def info(self, message: str) -> None:
        self._logger.info(message)

    def warning(self, message: str) -> None:
        self._logger.warning(message)

    def error(self, message: str) -> None:
        self._logger.error(message)

    def debug(self, message: str) -> None:
        self._logger.debug(message)

    def critical(self, message: str) -> None:
        self._logger.critical(message)

    # ---- Domain specific convenience wrappers ----
    def log_app_start(self) -> None:
        self.info(f"Application started: {Config.APP_NAME} v{Config.APP_VERSION}")

    def log_login(self, email: str, success: bool) -> None:
        status = "SUCCESS" if success else "FAILED"
        self.info(f"Login attempt for '{email}': {status}")

    def log_registration(self, email: str) -> None:
        self.info(f"New user registered: {email}")

    def log_profile_creation(self, email: str) -> None:
        self.info(f"Profile created/updated for: {email}")

    def log_recommendation(self, email: str, count: int) -> None:
        self.info(f"Generated {count} recommendations for: {email}")

    def log_roadmap_generation(self, email: str, career_name: str) -> None:
        self.info(f"Roadmap generated for '{career_name}' (user: {email})")

    def log_report_generation(self, email: str, report_path: str) -> None:
        self.info(f"Report generated for '{email}' at {report_path}")

    def log_database_error(self, message: str) -> None:
        self.error(f"DATABASE ERROR: {message}")

    def log_exception(self, message: str) -> None:
        self._logger.exception(message)
