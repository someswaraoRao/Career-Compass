"""
validator.py
============
ValidationManager: centralised field-validation rules.

Design decision:
    Validation logic lives here (not scattered across auth.py/ui.py) so
    that both the UI layer and the AuthenticationManager reuse
    identical rules -- avoiding duplicated/divergent regex patterns.
"""

from __future__ import annotations
import re
from typing import Any, Dict, List, Tuple

from src.config import Config


class ValidationError(Exception):
    """Raised when user-supplied data fails validation."""


class ValidationManager:
    """Stateless collection of validation routines (regex + business rules)."""

    @staticmethod
    def validate_name(name: str) -> Tuple[bool, str]:
        if not name or not name.strip():
            return False, "Name cannot be empty."
        if not re.match(Config.NAME_REGEX, name.strip()):
            return False, "Name must contain only letters, spaces, and . ' -"
        return True, ""

    @staticmethod
    def validate_email(email: str) -> Tuple[bool, str]:
        if not email or not email.strip():
            return False, "Email cannot be empty."
        if not re.match(Config.EMAIL_REGEX, email.strip()):
            return False, "Email format is invalid."
        return True, ""

    @staticmethod
    def validate_phone(phone: str) -> Tuple[bool, str]:
        if not phone or not phone.strip():
            return False, "Phone number cannot be empty."
        cleaned = re.sub(r"[\s\-()]", "", phone.strip())
        if not re.match(Config.PHONE_REGEX, cleaned):
            return False, "Phone number must be a valid 10-digit mobile number."
        return True, ""

    @staticmethod
    def validate_age(age: Any) -> Tuple[bool, str]:
        try:
            age_int = int(age)
        except (ValueError, TypeError):
            return False, "Age must be a whole number."
        if not (Config.MIN_AGE <= age_int <= Config.MAX_AGE):
            return False, f"Age must be between {Config.MIN_AGE} and {Config.MAX_AGE}."
        return True, ""

    @staticmethod
    def validate_not_empty(value: str, field_name: str) -> Tuple[bool, str]:
        if value is None or not str(value).strip():
            return False, f"{field_name} cannot be empty."
        return True, ""

    @staticmethod
    def validate_password(password: str) -> Tuple[bool, str]:
        if not password or len(password) < 6:
            return False, "Password must be at least 6 characters long."
        return True, ""

    @staticmethod
    def validate_resume_file(path: str) -> Tuple[bool, str]:
        lowered = path.lower()
        if not lowered.endswith(Config.ALLOWED_RESUME_EXTENSIONS):
            allowed = ", ".join(Config.ALLOWED_RESUME_EXTENSIONS)
            return False, f"Resume must be one of these file types: {allowed}"
        return True, ""

    @classmethod
    def validate_user_profile(cls, data: Dict[str, Any]) -> List[str]:
        """
        Runs all field validations for a user profile and returns a list
        of error messages (empty list means the profile is valid).
        """
        errors: List[str] = []

        checks = [
            cls.validate_name(data.get("name", "")),
            cls.validate_email(data.get("email", "")),
            cls.validate_phone(data.get("phone", "")),
            cls.validate_age(data.get("age", "")),
            cls.validate_not_empty(data.get("education", ""), "Education"),
            cls.validate_not_empty(data.get("degree", ""), "Degree"),
        ]
        for is_valid, message in checks:
            if not is_valid:
                errors.append(message)

        skills = data.get("skills", [])
        if not skills:
            errors.append("At least one skill must be provided.")

        interests = data.get("interests", [])
        if not interests:
            errors.append("At least one interest must be provided.")

        return errors
