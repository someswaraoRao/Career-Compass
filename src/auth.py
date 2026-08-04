"""
auth.py
=======
AuthenticationManager handles user registration and login.

Design decision:
    Passwords are never stored in plain text. We hash with SHA-256 plus
    a per-install pepper from Config (a lightweight approach appropriate
    for an academic project; a real production system would use bcrypt/
    argon2 with per-user salts). All validation is delegated to
    ValidationManager to avoid duplicating regex rules.
"""

from __future__ import annotations
import hashlib
from typing import List, Optional, Tuple

from src.database import DatabaseManager, DatabaseError
from src.models import User
from src.validator import ValidationManager
from src.logger import LoggerManager


class AuthenticationError(Exception):
    """Raised for login/registration failures."""


class AuthenticationManager:
    """Coordinates registration and login, delegating storage to DatabaseManager."""

    _PEPPER = "career_compass_static_pepper_v1"  # academic-project level security

    def __init__(self, db_manager: DatabaseManager):
        self._db = db_manager
        self._logger = LoggerManager()
        self._current_user: Optional[User] = None

    # ------------------------------------------------------------------
    # Password hashing helpers
    # ------------------------------------------------------------------
    @classmethod
    def _hash_password(cls, password: str) -> str:
        salted = f"{password}{cls._PEPPER}".encode("utf-8")
        return hashlib.sha256(salted).hexdigest()

    # ------------------------------------------------------------------
    # Registration
    # ------------------------------------------------------------------
    def register(self, profile: dict, password: str) -> Tuple[bool, List[str]]:
        """
        Validates and registers a new user.
        Returns (success, list_of_error_messages).
        """
        errors = ValidationManager.validate_user_profile(profile)

        is_valid_pw, pw_message = ValidationManager.validate_password(password)
        if not is_valid_pw:
            errors.append(pw_message)

        email = profile.get("email", "").strip().lower()
        try:
            if email and self._db.email_exists(email):
                errors.append("An account with this email already exists.")
        except DatabaseError as exc:
            errors.append(f"Could not verify email uniqueness: {exc}")

        if errors:
            self._logger.log_registration(f"{email} (FAILED: {'; '.join(errors)})")
            return False, errors

        user = User(
            name=profile["name"].strip(),
            email=email,
            phone=profile["phone"].strip(),
            age=int(profile["age"]),
            gender=profile.get("gender", ""),
            education=profile.get("education", ""),
            degree=profile.get("degree", ""),
            college=profile.get("college", ""),
            graduation_year=int(profile.get("graduation_year") or 0),
            experience=float(profile.get("experience") or 0),
            skills=profile.get("skills", []),
            interests=profile.get("interests", []),
            preferred_industry=profile.get("preferred_industry", ""),
            career_goal=profile.get("career_goal", ""),
            location=profile.get("location", ""),
            password_hash=self._hash_password(password),
        )

        try:
            user_id = self._db.create_user(user)
            user.user_id = user_id
        except DatabaseError as exc:
            return False, [f"Registration failed due to a database error: {exc}"]

        self._current_user = user
        return True, []

    # ------------------------------------------------------------------
    # Login
    # ------------------------------------------------------------------
    def login(self, email: str, password: str) -> Tuple[bool, Optional[User], str]:
        """
        Attempts to authenticate a user.
        Returns (success, user_or_None, message).
        """
        email = (email or "").strip().lower()
        if not email or not password:
            return False, None, "Email and password are required."

        try:
            user = self._db.get_user_by_email(email)
        except DatabaseError as exc:
            self._logger.log_database_error(str(exc))
            return False, None, "A database error occurred while logging in."

        if user is None:
            self._logger.log_login(email, success=False)
            return False, None, "No account found with this email."

        if user.password_hash != self._hash_password(password):
            self._logger.log_login(email, success=False)
            return False, None, "Incorrect password."

        self._logger.log_login(email, success=True)
        self._current_user = user
        return True, user, "Login successful."

    def logout(self) -> None:
        if self._current_user:
            self._logger.info(f"User logged out: {self._current_user.email}")
        self._current_user = None

    @property
    def current_user(self) -> Optional[User]:
        return self._current_user
