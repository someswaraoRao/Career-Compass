"""Authentication for local web accounts, separate from desktop accounts."""
import os
import re
import secrets
import sqlite3
from contextlib import closing
from pathlib import Path

from flask import jsonify, request, session
from werkzeug.security import check_password_hash, generate_password_hash


def register_auth(app):
    app.config.update(
        SECRET_KEY=os.environ.get("CAREER_COMPASS_SECRET_KEY") or secrets.token_hex(32),
        SESSION_COOKIE_NAME="career_compass_session",
        SESSION_COOKIE_SAMESITE="Strict",
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SECURE=os.environ.get("CAREER_COMPASS_HTTPS") == "1",
    )
    app.config.setdefault("WEB_ACCOUNTS_DB", Path(app.instance_path) / "accounts.sqlite3")

    def connect():
        path = Path(app.config["WEB_ACCOUNTS_DB"])
        path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(path)
        connection.execute(
            "CREATE TABLE IF NOT EXISTS accounts "
            "(email TEXT PRIMARY KEY, name TEXT NOT NULL, password_hash TEXT NOT NULL)"
        )
        return connection

    @app.get("/api/session")
    def current_session():
        return jsonify(user=session.get("user"))

    @app.post("/api/signup")
    @app.post("/api/login")
    def authenticate():
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return jsonify(error="Send your account details as JSON."), 400
        email = data.get("email")
        password = data.get("password")
        if not isinstance(email, str) or not isinstance(password, str):
            return jsonify(error="Enter your email and password."), 400
        email = email.strip().lower()
        if len(email) > 254 or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email) or len(password) > 128:
            return jsonify(error="Enter a valid email and a password up to 128 characters."), 400

        with closing(connect()) as connection:
            if request.path == "/api/signup":
                name = data.get("name")
                if not isinstance(name, str) or not 1 <= len(name.strip()) <= 80 or len(password) < 12:
                    return jsonify(error="Enter your name and a password of 12 to 128 characters."), 400
                name = name.strip()
                try:
                    with connection:
                        connection.execute(
                            "INSERT INTO accounts VALUES (?, ?, ?)",
                            (email, name, generate_password_hash(password)),
                        )
                except sqlite3.IntegrityError:
                    return jsonify(error="An account already exists for this email. Sign in instead."), 409
            else:
                row = connection.execute(
                    "SELECT name, password_hash FROM accounts WHERE email = ?", (email,)
                ).fetchone()
                if row is None or not check_password_hash(row[1], password):
                    return jsonify(error="Email or password is incorrect."), 401
                name = row[0]
        session.clear()
        session["user"] = {"name": name, "email": email}
        return jsonify(user=session["user"]), 201 if request.path == "/api/signup" else 200

    @app.post("/api/logout")
    def logout():
        if not request.is_json:
            return jsonify(error="Send a JSON request."), 400
        session.clear()
        return jsonify(user=None)
