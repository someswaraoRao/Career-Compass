"""
resume_parser.py
=================
ResumeParser: reads a .txt or .pdf resume and extracts a best-effort
candidate profile (name, email, phone, education, skills, interests,
experience) that can be used to pre-fill the registration form.

Design decision:
    Parsing a resume reliably is an open-ended NLP problem; instead of
    trying to be "smart", this module is transparent and rule-based:
    regexes for contact details, a keyword scan against curated
    skills.json/interests.json lists, and simple heuristics for
    education/experience. Every extracted field is reported alongside a
    confidence flag so the UI can visually mark auto-filled fields for
    the student to double check -- the student always stays in control,
    per the "review/edit before saving" requirement.
"""

from __future__ import annotations
import os
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from src.config import Config
from src.utils import read_json, normalize_token


class ResumeParseError(Exception):
    """Raised when a resume file cannot be read or parsed."""


@dataclass
class ParsedResume:
    """Best-effort profile extracted from a resume, plus parser diagnostics."""

    name: str = ""
    email: str = ""
    phone: str = ""
    education: str = ""
    degree: str = ""
    college: str = ""
    graduation_year: int = 0
    experience: float = 0.0
    skills: List[str] = field(default_factory=list)
    interests: List[str] = field(default_factory=list)
    raw_text: str = ""
    warnings: List[str] = field(default_factory=list)

    def to_profile_dict(self) -> dict:
        """Shape matching the fields the RegisterScreen form expects."""
        return {
            "name": self.name,
            "email": self.email,
            "phone": self.phone,
            "education": self.education,
            "degree": self.degree,
            "college": self.college,
            "graduation_year": self.graduation_year,
            "experience": self.experience,
            "skills": self.skills,
            "interests": self.interests,
        }


class ResumeParser:
    """Extracts a ParsedResume from a .txt or .pdf file on disk."""

    _EMAIL_RE = re.compile(r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+")
    _PHONE_RE = re.compile(r"(?:\+?91[-\s]?)?[6-9]\d{9}\b")
    _YEAR_RE = re.compile(r"\b(19|20)\d{2}\b")
    _EXPERIENCE_RE = re.compile(
        r"(\d+(?:\.\d+)?)\+?\s*(?:years?|yrs?)\s*(?:of)?\s*experience", re.IGNORECASE
    )

    _DEGREE_HINTS = {
        "phd": "PhD", "doctorate": "PhD",
        "m.tech": "Master", "mtech": "Master", "m.sc": "Master", "msc": "Master",
        "mca": "Master", "mba": "Master", "master": "Master", "postgraduate": "Master",
        "b.tech": "Bachelor", "btech": "Bachelor", "b.e": "Bachelor", "be ": "Bachelor",
        "b.sc": "Bachelor", "bsc": "Bachelor", "bca": "Bachelor", "bachelor": "Bachelor",
        "undergraduate": "Bachelor", "diploma": "Diploma", "high school": "High School",
    }

    def __init__(self, skills_path: str = Config.SKILLS_JSON_PATH,
                 interests_path: str = Config.INTERESTS_JSON_PATH):
        self._skills_path = skills_path
        self._interests_path = interests_path
        self._skill_vocab: Optional[List[str]] = None
        self._interest_vocab: Optional[List[str]] = None

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def parse(self, file_path: str) -> ParsedResume:
        """Reads `file_path` (.txt or .pdf) and returns a ParsedResume."""
        if not os.path.isfile(file_path):
            raise ResumeParseError(f"File not found: {file_path}")

        ext = os.path.splitext(file_path)[1].lower()
        if ext == ".txt":
            text = self._read_txt(file_path)
        elif ext == ".pdf":
            text = self._read_pdf(file_path)
        else:
            raise ResumeParseError(
                f"Unsupported resume format '{ext}'. Only .txt and .pdf are supported."
            )

        if not text.strip():
            raise ResumeParseError("The resume file appears to be empty or unreadable.")

        return self._extract(text)

    # ------------------------------------------------------------------
    # File readers
    # ------------------------------------------------------------------
    @staticmethod
    def _read_txt(file_path: str) -> str:
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            return f.read()

    @staticmethod
    def _read_pdf(file_path: str) -> str:
        try:
            from pypdf import PdfReader
        except ImportError as exc:
            raise ResumeParseError(
                "Reading PDF resumes requires the 'pypdf' package. "
                "Install it with: pip install pypdf"
            ) from exc

        try:
            reader = PdfReader(file_path)
            pages_text = [page.extract_text() or "" for page in reader.pages]
        except Exception as exc:  # noqa: BLE001 -- surface any pypdf failure uniformly
            raise ResumeParseError(f"Could not read PDF resume: {exc}") from exc

        return "\n".join(pages_text)

    # ------------------------------------------------------------------
    # Vocabulary loading
    # ------------------------------------------------------------------
    def _load_vocab(self, path: str, key: str) -> List[str]:
        try:
            data = read_json(path)
            return list(data.get(key, []))
        except (FileNotFoundError, ValueError):
            return []

    @property
    def skill_vocab(self) -> List[str]:
        if self._skill_vocab is None:
            self._skill_vocab = self._load_vocab(self._skills_path, "skills")
        return self._skill_vocab

    @property
    def interest_vocab(self) -> List[str]:
        if self._interest_vocab is None:
            self._interest_vocab = self._load_vocab(self._interests_path, "interests")
        return self._interest_vocab

    # ------------------------------------------------------------------
    # Extraction logic
    # ------------------------------------------------------------------
    def _extract(self, text: str) -> ParsedResume:
        parsed = ParsedResume(raw_text=text)
        warnings: List[str] = []

        parsed.name = self._extract_name(text)
        if not parsed.name:
            warnings.append("Could not confidently detect your name -- please fill it in.")

        email_match = self._EMAIL_RE.search(text)
        parsed.email = email_match.group(0) if email_match else ""
        if not parsed.email:
            warnings.append("No email address found -- please add one.")

        phone_match = self._PHONE_RE.search(text)
        parsed.phone = phone_match.group(0)[-10:] if phone_match else ""
        if not parsed.phone:
            warnings.append("No phone number found -- please add one.")

        parsed.education, parsed.degree = self._extract_education(text)
        if not parsed.education:
            warnings.append("Education level not detected -- please select it manually.")

        parsed.graduation_year = self._extract_graduation_year(text)

        parsed.experience = self._extract_experience(text)

        parsed.skills = self._match_vocab(text, self.skill_vocab)
        if not parsed.skills:
            warnings.append("No known skills matched -- please list your skills manually.")

        parsed.interests = self._match_vocab(text, self.interest_vocab)
        if not parsed.interests:
            warnings.append("No interests detected -- please add a few.")

        parsed.warnings = warnings
        return parsed

    @staticmethod
    def _extract_name(text: str) -> str:
        """
        Heuristic: the resume's name is usually the first non-empty line
        that isn't itself an email/phone/URL and looks like a plain name
        (short, mostly alphabetic, no digits).
        """
        for line in text.splitlines():
            candidate = line.strip()
            if not candidate:
                continue
            if "@" in candidate or re.search(r"\d", candidate):
                continue
            if len(candidate.split()) > 5 or len(candidate) > 60:
                continue
            if re.match(r"^[A-Za-z][A-Za-z\s.'-]+$", candidate):
                return candidate.title()
        return ""

    @classmethod
    def _extract_education(cls, text: str) -> tuple:
        lowered = text.lower()
        for hint, level in cls._DEGREE_HINTS.items():
            if hint in lowered:
                return level, hint.upper() if len(hint) <= 5 else hint.title()
        return "", ""

    @classmethod
    def _extract_graduation_year(cls, text: str) -> int:
        years = [int(y) for y in re.findall(r"\b(19\d{2}|20\d{2})\b", text)]
        return max(years) if years else 0

    @classmethod
    def _extract_experience(cls, text: str) -> float:
        match = cls._EXPERIENCE_RE.search(text)
        if match:
            try:
                return float(match.group(1))
            except ValueError:
                return 0.0
        return 0.0

    @staticmethod
    def _match_vocab(text: str, vocab: List[str]) -> List[str]:
        """Case-insensitive whole-word/phrase match of each vocab entry in text."""
        normalized_text = normalize_token(text)
        matched = []
        for term in vocab:
            pattern = r"(?<![a-z0-9])" + re.escape(normalize_token(term)) + r"(?![a-z0-9])"
            if re.search(pattern, normalized_text):
                matched.append(term)
        return matched
