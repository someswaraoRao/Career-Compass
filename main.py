"""
main.py
=======
Entry point for Career Compass.

Design decision:
    main.py stays intentionally thin -- it only wires up top-level
    exception handling around ui.launch_app() so that any unexpected
    error is logged (never crashing silently to the terminal) and shown
    to the user in a friendly way, per the "application should never
    crash" requirement.
"""

from __future__ import annotations
import sys
import traceback

from src.config import Config
from src.logger import LoggerManager


def main() -> None:
    Config.ensure_directories()
    logger = LoggerManager()
    try:
        from src.ui import launch_app
        launch_app()
    except ImportError as exc:
        logger.critical(f"Missing dependency: {exc}")
        print(
            "Career Compass could not start because a required package is missing.\n"
            f"Details: {exc}\n"
            "Try running: pip install -r requirements.txt"
        )
        sys.exit(1)
    except Exception as exc:  # noqa: BLE001 -- top-level safety net by design
        logger.log_exception(f"Unhandled exception at top level: {exc}")
        print(
            "Career Compass encountered an unexpected error and had to close.\n"
            f"Details: {exc}\n"
            "See logs/career_compass.log for the full traceback."
        )
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
