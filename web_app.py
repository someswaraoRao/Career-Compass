"""Local web interface for the Career Compass recommendation engine."""
from pathlib import Path
from tempfile import TemporaryDirectory

from flask import Flask, jsonify, request, send_from_directory, session

from src.config import Config
from src.models import Career, User
from src.recommendation import RecommendationEngine
from src.resume_parser import ResumeParseError, ResumeParser
from src.roadmap import RoadmapGenerator
from src.utils import read_csv_rows, split_pipe_list
from src.web_auth import register_auth, save_assessment

WEB = Path(__file__).resolve().parent / "web"
app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024
Config.ensure_directories()
connect_web_accounts = register_auth(app)


@app.get("/")
@app.get("/login")
@app.get("/signup")
@app.get("/explore")
def index():
    return send_from_directory(WEB, "index.html")


@app.get("/app.js")
@app.get("/style.css")
def frontend():
    return send_from_directory(WEB, request.path[1:])


@app.get("/vendor/react")
@app.get("/vendor/react-dom")
@app.get("/vendor/scheduler")
def vendor():
    package = request.path.rsplit("/", 1)[-1]
    return send_from_directory(WEB / "node_modules" / package / "umd", {
        "react": "react.production.min.js",
        "react-dom": "react-dom.production.min.js",
        "scheduler": "scheduler.production.min.js",
    }[package])


@app.errorhandler(413)
def too_large(_error):
    return jsonify(error="Choose a résumé smaller than 5 MB."), 413


@app.post("/api/resume")
def parse_resume():
    upload = request.files.get("resume")
    extension = Path(upload.filename or "").suffix.lower() if upload else ""
    if extension not in {".txt", ".pdf"}:
        return jsonify(error="Choose a PDF or TXT résumé."), 400

    with TemporaryDirectory() as directory:
        path = Path(directory) / ("resume" + extension)
        upload.save(path)
        try:
            parsed = ResumeParser().parse(str(path))
        except ResumeParseError:
            return jsonify(error="This résumé could not be read. Try a text-based PDF or TXT file."), 422

    return jsonify(profile=parsed.to_profile_dict(), warnings=parsed.warnings)


def load_careers():
    return [
        Career(
            career_id=None, name=row["name"], category=row["category"],
            description=row["description"], education_required=row["education_required"],
            experience_required=float(row["experience_required"]),
            required_skills=split_pipe_list(row["required_skills"]),
            preferred_interests=split_pipe_list(row["preferred_interests"]),
            average_salary=float(row["average_salary"]), difficulty=row["difficulty"],
            future_demand=row["future_demand"],
        )
        for row in read_csv_rows(str(WEB.parent / "database" / "careers.csv"))
    ]


@app.post("/api/recommendations")
def recommend():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(error="Enter your profile details."), 400

    fields = ("skills", "interests", "education", "career_goal")
    if any(not isinstance(data.get(field, ""), str) for field in fields):
        return jsonify(error="Use text for profile fields."), 400
    experience = data.get("experience", 0)
    if type(experience) not in (int, float) or not 0 <= experience <= 80:
        return jsonify(error="Enter years of experience between 0 and 80."), 400

    skills = [value.strip() for value in data.get("skills", "").split(",") if value.strip()]
    interests = [value.strip() for value in data.get("interests", "").split(",") if value.strip()]
    if not skills:
        return jsonify(error="Enter at least one skill."), 400

    user = User(
        name="Guest", email="web-guest", phone="", age=18, gender="",
        education=data.get("education", ""), degree="", college="", graduation_year=0,
        experience=experience, skills=skills, interests=interests,
        career_goal=data.get("career_goal", "").strip(),
    )
    roadmap = RoadmapGenerator()
    results = [
        {
            **result.to_dict(),
            "description": result.career.description,
            "roadmap": roadmap.generate_roadmap(result.career),
            "resources": roadmap.get_resources_for_missing_skills(result.missing_skills),
        }
        for result in RecommendationEngine().recommend(user, load_careers())
    ]
    account = session.get("user")
    if account:
        profile = {field: data.get(field, "").strip() for field in fields}
        profile["experience"] = experience
        save_assessment(connect_web_accounts, account["email"], {
            "profile": profile, "results": results,
        })
    return jsonify(results=results, saved=bool(account)), 200, {"Cache-Control": "no-store"}


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5050)
