"""
models.py
=========
Domain model classes: User and Career.

Design decision:
    These are plain data-holding classes with encapsulated attributes
    (getters/setters) and helper methods for converting to/from the
    representations used by other layers (DB rows, dicts). They contain
    NO database or file I/O logic -- that responsibility belongs to
    DatabaseManager. This keeps a clean separation between the domain
    model and persistence (Single Responsibility Principle).
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import List, Optional
from datetime import datetime


class Person:
    """
    Base class capturing attributes common to any human profile.
    User inherits from Person to demonstrate inheritance, even though
    Career Compass currently only has one type of person (the job seeker).
    """

    def __init__(self, name: str, email: str, phone: str, age: int, gender: str):
        self._name = name
        self._email = email
        self._phone = phone
        self._age = age
        self._gender = gender

    # ---- Getters ----
    @property
    def name(self) -> str:
        return self._name

    @property
    def email(self) -> str:
        return self._email

    @property
    def phone(self) -> str:
        return self._phone

    @property
    def age(self) -> int:
        return self._age

    @property
    def gender(self) -> str:
        return self._gender

    # ---- Setters ----
    @name.setter
    def name(self, value: str) -> None:
        self._name = value

    @email.setter
    def email(self, value: str) -> None:
        self._email = value

    @phone.setter
    def phone(self, value: str) -> None:
        self._phone = value

    @age.setter
    def age(self, value: int) -> None:
        self._age = value

    @gender.setter
    def gender(self, value: str) -> None:
        self._gender = value


class User(Person):
    """
    Represents a job seeker / student using Career Compass.
    Composition: a User "has-a" list of skills and interests, rather than
    inheriting from a Skills/Interests class.
    """

    def __init__(
        self,
        name: str,
        email: str,
        phone: str,
        age: int,
        gender: str,
        education: str,
        degree: str,
        college: str,
        graduation_year: int,
        experience: float,
        skills: Optional[List[str]] = None,
        interests: Optional[List[str]] = None,
        preferred_industry: str = "",
        career_goal: str = "",
        location: str = "",
        password_hash: str = "",
        user_id: Optional[int] = None,
        created_at: Optional[str] = None,
    ):
        super().__init__(name, email, phone, age, gender)
        self._user_id = user_id
        self._education = education
        self._degree = degree
        self._college = college
        self._graduation_year = graduation_year
        self._experience = experience
        self._skills: List[str] = [s.strip() for s in (skills or []) if s.strip()]
        self._interests: List[str] = [i.strip() for i in (interests or []) if i.strip()]
        self._preferred_industry = preferred_industry
        self._career_goal = career_goal
        self._location = location
        self._password_hash = password_hash
        self._created_at = created_at or datetime.now().isoformat(timespec="seconds")

    # ---- Getters ----
    @property
    def user_id(self) -> Optional[int]:
        return self._user_id

    @property
    def education(self) -> str:
        return self._education

    @property
    def degree(self) -> str:
        return self._degree

    @property
    def college(self) -> str:
        return self._college

    @property
    def graduation_year(self) -> int:
        return self._graduation_year

    @property
    def experience(self) -> float:
        return self._experience

    @property
    def skills(self) -> List[str]:
        return list(self._skills)

    @property
    def interests(self) -> List[str]:
        return list(self._interests)

    @property
    def preferred_industry(self) -> str:
        return self._preferred_industry

    @property
    def career_goal(self) -> str:
        return self._career_goal

    @property
    def location(self) -> str:
        return self._location

    @property
    def password_hash(self) -> str:
        return self._password_hash

    @property
    def created_at(self) -> str:
        return self._created_at

    # ---- Setters ----
    @user_id.setter
    def user_id(self, value: int) -> None:
        self._user_id = value

    @skills.setter
    def skills(self, value: List[str]) -> None:
        self._skills = [s.strip() for s in value if s.strip()]

    @interests.setter
    def interests(self, value: List[str]) -> None:
        self._interests = [i.strip() for i in value if i.strip()]

    @career_goal.setter
    def career_goal(self, value: str) -> None:
        self._career_goal = value

    # ---- Helper methods ----
    def add_skill(self, skill: str) -> None:
        skill = skill.strip()
        if skill and skill.lower() not in [s.lower() for s in self._skills]:
            self._skills.append(skill)

    def add_interest(self, interest: str) -> None:
        interest = interest.strip()
        if interest and interest.lower() not in [i.lower() for i in self._interests]:
            self._interests.append(interest)

    def to_dict(self) -> dict:
        """Serialize the user to a plain dict (used for JSON reports)."""
        return {
            "user_id": self._user_id,
            "name": self.name,
            "email": self.email,
            "phone": self.phone,
            "age": self.age,
            "gender": self.gender,
            "education": self._education,
            "degree": self._degree,
            "college": self._college,
            "graduation_year": self._graduation_year,
            "experience": self._experience,
            "skills": self._skills,
            "interests": self._interests,
            "preferred_industry": self._preferred_industry,
            "career_goal": self._career_goal,
            "location": self._location,
            "created_at": self._created_at,
        }

    def __repr__(self) -> str:
        return f"User(id={self._user_id}, name={self.name!r}, email={self.email!r})"


@dataclass
class Career:
    """
    Represents a single career profile loaded from careers.csv / DB.
    A dataclass is used here since Career is largely a value object
    (data plus small helper methods), unlike User which has richer
    behaviour and validation needs.
    """

    career_id: Optional[int]
    name: str
    category: str
    description: str
    education_required: str
    experience_required: float
    required_skills: List[str] = field(default_factory=list)
    preferred_interests: List[str] = field(default_factory=list)
    average_salary: float = 0.0
    difficulty: str = "Medium"
    future_demand: str = "Medium"

    def to_dict(self) -> dict:
        return {
            "career_id": self.career_id,
            "name": self.name,
            "category": self.category,
            "description": self.description,
            "education_required": self.education_required,
            "experience_required": self.experience_required,
            "required_skills": self.required_skills,
            "preferred_interests": self.preferred_interests,
            "average_salary": self.average_salary,
            "difficulty": self.difficulty,
            "future_demand": self.future_demand,
        }

    def __repr__(self) -> str:
        return f"Career(name={self.name!r}, category={self.category!r})"
