"""
database.py
============
DatabaseManager: the single gateway between the application and MySQL.

Design decision:
    Every SQL statement lives in this file. Other modules (auth,
    recommendation, roadmap, report) never touch mysql.connector
    directly -- they call DatabaseManager methods instead. This means
    the storage engine could later be swapped by editing only this
    file.

Connection target:
    Reads host/port/user/password/database from Config (see config.py),
    which in turn reads them from environment variables so the same
    code works across machines without edits. Defaults point at a
    local MySQL/MariaDB server and a database named "career_compass".
"""

from __future__ import annotations
import json
from contextlib import contextmanager
from datetime import datetime
from typing import Iterator, List, Optional

import pandas as pd
import mysql.connector
from mysql.connector import errorcode
from mysql.connector.cursor import MySQLCursorDict

from src.config import Config
from src.models import User, Career
from src.logger import LoggerManager
from src.utils import split_pipe_list


class DatabaseError(Exception):
    """Raised for any unrecoverable database operation failure."""


# MySQL error codes that mean "this object already exists" -- safe to
# ignore when re-running schema.sql on every startup (mirrors SQLite's
# "IF NOT EXISTS" behaviour for statements MySQL doesn't support that
# way, e.g. CREATE INDEX).
_ALREADY_EXISTS_ERRNOS = {
    errorcode.ER_TABLE_EXISTS_ERROR,   # CREATE TABLE
    errorcode.ER_DUP_KEYNAME,          # CREATE INDEX
}


class DatabaseManager:
    """Encapsulates all MySQL access for Career Compass."""

    def __init__(
        self,
        host: str = Config.DB_HOST,
        port: int = Config.DB_PORT,
        user: str = Config.DB_USER,
        password: str = Config.DB_PASSWORD,
        database: str = Config.DB_NAME,
    ):
        Config.ensure_directories()
        self._conn_params = dict(
            host=host, port=port, user=user, password=password,
            database=database,
        )
        self._logger = LoggerManager()
        self._ensure_database_exists()
        self._initialize_schema()
        self._seed_careers_if_empty()

    # ------------------------------------------------------------------
    # Connection handling
    # ------------------------------------------------------------------
    def _ensure_database_exists(self) -> None:
        """Creates the target database if it does not already exist."""
        params = {k: v for k, v in self._conn_params.items() if k != "database"}
        try:
            conn = mysql.connector.connect(**params)
            cursor = conn.cursor()
            cursor.execute(
                f"CREATE DATABASE IF NOT EXISTS `{self._conn_params['database']}` "
                "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
            cursor.close()
            conn.close()
        except mysql.connector.Error as exc:
            self._logger.log_database_error(f"Could not ensure database exists: {exc}")
            raise DatabaseError(
                f"Could not connect to MySQL server at "
                f"{self._conn_params['host']}:{self._conn_params['port']} "
                f"to create/verify database '{self._conn_params['database']}': {exc}"
            ) from exc

    @contextmanager
    def _get_connection(self) -> Iterator[mysql.connector.MySQLConnection]:
        try:
            conn = mysql.connector.connect(**self._conn_params)
        except mysql.connector.Error as exc:
            self._logger.log_database_error(f"Connection failed: {exc}")
            raise DatabaseError(f"Could not connect to MySQL database: {exc}") from exc
        try:
            yield conn
            conn.commit()
        except mysql.connector.Error as exc:
            conn.rollback()
            self._logger.log_database_error(str(exc))
            raise DatabaseError(str(exc)) from exc
        finally:
            conn.close()

    @staticmethod
    def _cursor(conn: mysql.connector.MySQLConnection) -> MySQLCursorDict:
        """Dict-style cursor so rows behave like sqlite3.Row (row['col'])."""
        return conn.cursor(dictionary=True)

    # ------------------------------------------------------------------
    # Schema initialization
    # ------------------------------------------------------------------
    @staticmethod
    def _split_sql_statements(sql_text: str) -> List[str]:
        """
        Splits a .sql file into individual statements on ';', while
        ignoring semicolons that appear inside '--' line comments or
        string literals.
        """
        statements = []
        buffer = []
        in_string = None  # holds the quote char if inside a string literal
        i = 0
        length = len(sql_text)
        while i < length:
            char = sql_text[i]

            # Skip line comments entirely (up to end of line).
            if in_string is None and sql_text[i:i + 2] == "--":
                newline = sql_text.find("\n", i)
                if newline == -1:
                    break
                i = newline + 1
                continue

            if in_string:
                buffer.append(char)
                if char == in_string:
                    in_string = None
                i += 1
                continue

            if char in ("'", '"'):
                in_string = char
                buffer.append(char)
                i += 1
                continue

            if char == ";":
                stmt = "".join(buffer).strip()
                if stmt:
                    statements.append(stmt)
                buffer = []
                i += 1
                continue

            buffer.append(char)
            i += 1

        trailing = "".join(buffer).strip()
        if trailing:
            statements.append(trailing)
        return statements

    def _initialize_schema(self) -> None:
        try:
            with open(Config.SCHEMA_PATH, "r", encoding="utf-8") as f:
                schema_sql = f.read()
            statements = self._split_sql_statements(schema_sql)
            with self._get_connection() as conn:
                cursor = conn.cursor()
                for statement in statements:
                    try:
                        cursor.execute(statement)
                    except mysql.connector.Error as exc:
                        if exc.errno in _ALREADY_EXISTS_ERRNOS:
                            continue
                        raise
                cursor.close()
            self._logger.info("Database schema verified/initialized.")
        except (FileNotFoundError, mysql.connector.Error) as exc:
            self._logger.log_database_error(f"Schema initialization failed: {exc}")
            raise DatabaseError(f"Could not initialize schema: {exc}") from exc

    # ------------------------------------------------------------------
    # Career dataset loading (from CSV via Pandas)
    # ------------------------------------------------------------------
    def _seed_careers_if_empty(self) -> None:
        """Load careers.csv into the Careers table only if it is empty."""
        with self._get_connection() as conn:
            cursor = self._cursor(conn)
            cursor.execute("SELECT COUNT(*) AS c FROM Careers")
            count = cursor.fetchone()["c"]
            cursor.close()
        if count > 0:
            self._logger.info(f"Careers table already populated ({count} rows).")
            return
        self.load_careers_from_csv(Config.CAREERS_CSV_PATH)

    def load_careers_from_csv(self, csv_path: str) -> int:
        """
        Reads careers.csv with Pandas and inserts each row (plus its
        pipe-separated skills/interests) into the relational tables.
        Returns the number of careers inserted.
        """
        try:
            df = pd.read_csv(csv_path)
        except (FileNotFoundError, pd.errors.ParserError) as exc:
            self._logger.log_database_error(f"Failed reading careers CSV: {exc}")
            raise DatabaseError(f"Could not read careers CSV: {exc}") from exc

        required_columns = {
            "name", "category", "description", "education_required",
            "experience_required", "required_skills", "preferred_interests",
            "average_salary", "difficulty", "future_demand",
        }
        missing = required_columns - set(df.columns)
        if missing:
            raise DatabaseError(f"careers.csv is missing columns: {missing}")

        inserted = 0
        with self._get_connection() as conn:
            cursor = conn.cursor()
            for _, row in df.iterrows():
                cursor.execute(
                    """INSERT IGNORE INTO Careers
                       (name, category, description, education_required,
                        experience_required, average_salary, difficulty, future_demand)
                       VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
                    (
                        str(row["name"]).strip(),
                        str(row["category"]).strip(),
                        str(row["description"]).strip(),
                        str(row["education_required"]).strip(),
                        float(row["experience_required"]),
                        float(row["average_salary"]),
                        str(row["difficulty"]).strip(),
                        str(row["future_demand"]).strip(),
                    ),
                )
                if cursor.rowcount == 0:
                    continue  # career already existed
                career_id = cursor.lastrowid
                inserted += 1

                for skill in split_pipe_list(row["required_skills"]):
                    cursor.execute(
                        "INSERT INTO CareerSkills (career_id, skill_name) VALUES (%s, %s)",
                        (career_id, skill),
                    )
                for interest in split_pipe_list(row["preferred_interests"]):
                    cursor.execute(
                        "INSERT INTO CareerInterests (career_id, interest_name) VALUES (%s, %s)",
                        (career_id, interest),
                    )
            cursor.close()
        self._logger.info(f"Loaded {inserted} new careers from CSV.")
        return inserted

    # ------------------------------------------------------------------
    # User CRUD
    # ------------------------------------------------------------------
    def email_exists(self, email: str) -> bool:
        with self._get_connection() as conn:
            cursor = self._cursor(conn)
            cursor.execute(
                "SELECT 1 FROM Users WHERE email = %s", (email.strip().lower(),)
            )
            row = cursor.fetchone()
            cursor.close()
        return row is not None

    def create_user(self, user: User) -> int:
        """Insert a new user (and their skills/interests). Returns new user_id."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """INSERT INTO Users
                   (name, email, phone, age, gender, education, degree, college,
                    graduation_year, experience, preferred_industry, career_goal,
                    location, password_hash, created_at)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                (
                    user.name, user.email.strip().lower(), user.phone, user.age,
                    user.gender, user.education, user.degree, user.college,
                    user.graduation_year, user.experience, user.preferred_industry,
                    user.career_goal, user.location, user.password_hash,
                    user.created_at,
                ),
            )
            user_id = cursor.lastrowid
            self._insert_user_skills(cursor, user_id, user.skills)
            self._insert_user_interests(cursor, user_id, user.interests)
            cursor.close()
        self._logger.log_registration(user.email)
        return user_id

    def update_user_profile(self, user: User) -> None:
        """Update an existing user's profile fields, skills and interests."""
        if user.user_id is None:
            raise DatabaseError("Cannot update a user without a user_id.")
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """UPDATE Users SET name=%s, phone=%s, age=%s, gender=%s, education=%s,
                   degree=%s, college=%s, graduation_year=%s, experience=%s,
                   preferred_industry=%s, career_goal=%s, location=%s
                   WHERE user_id=%s""",
                (
                    user.name, user.phone, user.age, user.gender, user.education,
                    user.degree, user.college, user.graduation_year, user.experience,
                    user.preferred_industry, user.career_goal, user.location,
                    user.user_id,
                ),
            )
            cursor.execute("DELETE FROM UserSkills WHERE user_id=%s", (user.user_id,))
            cursor.execute("DELETE FROM UserInterests WHERE user_id=%s", (user.user_id,))
            self._insert_user_skills(cursor, user.user_id, user.skills)
            self._insert_user_interests(cursor, user.user_id, user.interests)
            cursor.close()
        self._logger.log_profile_creation(user.email)

    @staticmethod
    def _insert_user_skills(cursor, user_id: int, skills: List[str]) -> None:
        for skill in skills:
            cursor.execute(
                "INSERT INTO UserSkills (user_id, skill_name) VALUES (%s, %s)",
                (user_id, skill),
            )

    @staticmethod
    def _insert_user_interests(cursor, user_id: int, interests: List[str]) -> None:
        for interest in interests:
            cursor.execute(
                "INSERT INTO UserInterests (user_id, interest_name) VALUES (%s, %s)",
                (user_id, interest),
            )

    def get_user_by_email(self, email: str) -> Optional[User]:
        with self._get_connection() as conn:
            cursor = self._cursor(conn)
            cursor.execute(
                "SELECT * FROM Users WHERE email = %s", (email.strip().lower(),)
            )
            row = cursor.fetchone()
            if row is None:
                cursor.close()
                return None
            cursor.execute(
                "SELECT skill_name FROM UserSkills WHERE user_id=%s", (row["user_id"],)
            )
            skills = [r["skill_name"] for r in cursor.fetchall()]
            cursor.execute(
                "SELECT interest_name FROM UserInterests WHERE user_id=%s", (row["user_id"],)
            )
            interests = [r["interest_name"] for r in cursor.fetchall()]
            cursor.close()
        return self._row_to_user(row, skills, interests)

    def get_user_by_id(self, user_id: int) -> Optional[User]:
        with self._get_connection() as conn:
            cursor = self._cursor(conn)
            cursor.execute("SELECT * FROM Users WHERE user_id = %s", (user_id,))
            row = cursor.fetchone()
            if row is None:
                cursor.close()
                return None
            cursor.execute(
                "SELECT skill_name FROM UserSkills WHERE user_id=%s", (user_id,)
            )
            skills = [r["skill_name"] for r in cursor.fetchall()]
            cursor.execute(
                "SELECT interest_name FROM UserInterests WHERE user_id=%s", (user_id,)
            )
            interests = [r["interest_name"] for r in cursor.fetchall()]
            cursor.close()
        return self._row_to_user(row, skills, interests)

    @staticmethod
    def _row_to_user(row: dict, skills: List[str], interests: List[str]) -> User:
        return User(
            name=row["name"], email=row["email"], phone=row["phone"], age=row["age"],
            gender=row["gender"], education=row["education"], degree=row["degree"],
            college=row["college"], graduation_year=row["graduation_year"],
            experience=float(row["experience"]) if row["experience"] is not None else 0.0,
            skills=skills, interests=interests,
            preferred_industry=row["preferred_industry"], career_goal=row["career_goal"],
            location=row["location"], password_hash=row["password_hash"],
            user_id=row["user_id"], created_at=row["created_at"],
        )

    # ------------------------------------------------------------------
    # Career retrieval
    # ------------------------------------------------------------------
    def get_all_careers(self) -> List[Career]:
        with self._get_connection() as conn:
            cursor = self._cursor(conn)
            cursor.execute("SELECT * FROM Careers")
            career_rows = cursor.fetchall()
            careers = []
            for row in career_rows:
                cursor.execute(
                    "SELECT skill_name FROM CareerSkills WHERE career_id=%s", (row["career_id"],)
                )
                skills = [r["skill_name"] for r in cursor.fetchall()]
                cursor.execute(
                    "SELECT interest_name FROM CareerInterests WHERE career_id=%s", (row["career_id"],)
                )
                interests = [r["interest_name"] for r in cursor.fetchall()]
                careers.append(self._row_to_career(row, skills, interests))
            cursor.close()
        return careers

    def get_career_by_name(self, name: str) -> Optional[Career]:
        with self._get_connection() as conn:
            cursor = self._cursor(conn)
            cursor.execute("SELECT * FROM Careers WHERE name = %s", (name,))
            row = cursor.fetchone()
            if row is None:
                cursor.close()
                return None
            cursor.execute(
                "SELECT skill_name FROM CareerSkills WHERE career_id=%s", (row["career_id"],)
            )
            skills = [r["skill_name"] for r in cursor.fetchall()]
            cursor.execute(
                "SELECT interest_name FROM CareerInterests WHERE career_id=%s", (row["career_id"],)
            )
            interests = [r["interest_name"] for r in cursor.fetchall()]
            cursor.close()
        return self._row_to_career(row, skills, interests)

    @staticmethod
    def _row_to_career(row: dict, skills: List[str], interests: List[str]) -> Career:
        return Career(
            career_id=row["career_id"], name=row["name"], category=row["category"],
            description=row["description"], education_required=row["education_required"],
            experience_required=float(row["experience_required"]) if row["experience_required"] is not None else 0.0,
            required_skills=skills,
            preferred_interests=interests,
            average_salary=float(row["average_salary"]) if row["average_salary"] is not None else 0.0,
            difficulty=row["difficulty"], future_demand=row["future_demand"],
        )

    # ------------------------------------------------------------------
    # Recommendations
    # ------------------------------------------------------------------
    def save_recommendations(self, user_id: int, ranked: List[dict]) -> None:
        """ranked: list of dicts with 'career_id' and 'compatibility' keys."""
        now = datetime.now().isoformat(timespec="seconds")
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM Recommendations WHERE user_id=%s", (user_id,))
            for item in ranked:
                cursor.execute(
                    """INSERT INTO Recommendations (user_id, career_id, compatibility, generated_at)
                       VALUES (%s, %s, %s, %s)""",
                    (user_id, item["career_id"], item["compatibility"], now),
                )
            cursor.close()

    # ------------------------------------------------------------------
    # Roadmaps
    # ------------------------------------------------------------------
    def save_roadmap(self, career_id: int, stages: List[dict]) -> None:
        """stages: list of {'stage_name', 'stage_order', 'topics': [...]}"""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM Roadmaps WHERE career_id=%s", (career_id,))
            for stage in stages:
                cursor.execute(
                    """INSERT INTO Roadmaps (career_id, stage_name, stage_order, topics)
                       VALUES (%s, %s, %s, %s)""",
                    (career_id, stage["stage_name"], stage["stage_order"],
                     json.dumps(stage["topics"])),
                )
            cursor.close()

    def get_roadmap(self, career_id: int) -> List[dict]:
        with self._get_connection() as conn:
            cursor = self._cursor(conn)
            cursor.execute(
                "SELECT * FROM Roadmaps WHERE career_id=%s ORDER BY stage_order",
                (career_id,),
            )
            rows = cursor.fetchall()
            cursor.close()
        return [
            {
                "stage_name": r["stage_name"],
                "stage_order": r["stage_order"],
                "topics": json.loads(r["topics"]),
            }
            for r in rows
        ]

    # ------------------------------------------------------------------
    # Reports
    # ------------------------------------------------------------------
    def save_report_record(self, user_id: int, file_path: str, fmt: str) -> None:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """INSERT INTO Reports (user_id, file_path, format, created_at)
                   VALUES (%s, %s, %s, %s)""",
                (user_id, file_path, fmt, datetime.now().isoformat(timespec="seconds")),
            )
            cursor.close()
