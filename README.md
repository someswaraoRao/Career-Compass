# Career Compass

**Personalized career guidance, from résumé analysis to a practical learning roadmap.**

![Python](https://img.shields.io/badge/Python-3776AB?style=flat-square&logo=python&logoColor=white) ![Flask](https://img.shields.io/badge/Flask-000000?style=flat-square&logo=flask&logoColor=white) ![React](https://img.shields.io/badge/React-20232A?style=flat-square&logo=react) ![MySQL](https://img.shields.io/badge/MySQL-4479A1?style=flat-square&logo=mysql&logoColor=white)

Career Compass is a Python-based application that helps students explore suitable career paths. It combines rule-based résumé parsing, weighted recommendations, and staged learning roadmaps, with both a Tkinter desktop interface and a Flask + React web interface.

## Features

- Import PDF or TXT résumés and review the extracted education, skills, interests and experience before saving.
- Match profiles against a curated career dataset and view the top 10 recommendations.
- Identify skill gaps and generate learning roadmaps across three stages: Foundations, Core Skills and Advanced.
- Export desktop career analysis reports in TXT and JSON.
- Explore careers as a guest on the web, or sign in to save assessments and track roadmap progress.

## Recommendation engine

| Profile factor | Weight |
| --- | ---: |
| Skills | 50% |
| Interests | 20% |
| Education | 15% |
| Experience | 10% |
| Career goal | 5% |

The weights are defined in `src/config.py`. Résumé extraction uses regular expressions and a curated keyword vocabulary rather than machine learning, keeping the matching process transparent and configurable.

## Project structure

```text
Career-Compass/
├── main.py           # Tkinter desktop entry point
├── web_app.py        # Flask server and REST endpoints
├── src/              # Models, authentication, parser, recommendations,
│                     # roadmaps, reports, validation and database access
├── web/              # React interface and styles
├── database/         # Career dataset and database schema
├── resources/        # Skill vocabulary and learning resources
├── sample/           # Sample résumé
├── tests/            # Unit tests
├── assets/           # UI assets
├── logs/             # Application logs
├── reports/          # Generated reports
├── resumes/          # Desktop résumé imports
└── roadmaps/         # Generated roadmap exports
```

## Getting started

Clone the repository and install Python dependencies:

```bash
git clone https://github.com/someswaraoRao/Career-Compass.git
cd Career-Compass
python -m pip install -r requirements.txt
```

### Web interface

With Node.js and npm installed, run:

```bash
npm ci --prefix web
python web_app.py
```

Open [http://127.0.0.1:5050](http://127.0.0.1:5050). Try `sample/sample_resume.txt`, review the imported profile and select **Find career matches**. Expand a match to view the roadmap and learning resources.

Guest mode reads the career CSV directly. Web accounts and saved progress use a separate local SQLite database. Passwords for web accounts use scrypt hashing; for persistent sessions configure `CAREER_COMPASS_SECRET_KEY`. Set `CAREER_COMPASS_HTTPS=1` when serving behind HTTPS for secure session cookies.

### Desktop interface

The desktop application requires Tkinter and a running MySQL/MariaDB server. Configure the connection using these environment variables as needed:

- `CAREER_COMPASS_DB_HOST`
- `CAREER_COMPASS_DB_PORT`
- `CAREER_COMPASS_DB_USER`
- `CAREER_COMPASS_DB_PASSWORD`
- `CAREER_COMPASS_DB_NAME`

Use your own local database credentials rather than committing them.

```bash
python main.py
```

Select **Create a new account (upload resume)** on the login screen. The sample résumé demonstrates registration form autofill. Desktop accounts and reports are separate from the web account workflow.

## Tests

```bash
python -m unittest discover -s tests -v
```

Tests cover configuration, data models and résumé parsing. PDF parsing uses `pypdf`.

---
Developed by [Someswara Rao Perabathula](https://github.com/someswaraoRao).
