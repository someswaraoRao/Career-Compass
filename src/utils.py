"""
utils.py
========
Small, stateless helper functions shared across the application
(JSON/CSV file I/O, string normalization). Validation rules live in
validator.py, not here -- this module has no business-logic opinions.
"""

from __future__ import annotations
import json
import re
import csv
from typing import Dict, List, Optional


def read_json(path: str) -> Optional[dict]:
    """Safely read a JSON file, returning None (and logging via caller) on failure."""
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def write_json(path: str, data: dict) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)


def read_csv_rows(path: str) -> List[Dict[str, str]]:
    with open(path, "r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def split_pipe_list(value: str) -> List[str]:
    """Careers CSV stores multi-valued fields separated by '|' (pipe)."""
    if not value:
        return []
    return [item.strip() for item in str(value).split("|") if item.strip()]


def normalize_token(token: str) -> str:
    """Lowercase + strip a skill/interest string for case-insensitive matching."""
    return re.sub(r"\s+", " ", token.strip().lower())
