# Career Compass

A pure-Python desktop application that guides students toward suitable
career paths, driven primarily by their **resume**. No web frameworks
are used anywhere — the UI is a native Tkinter desktop app, and data is
stored locally in SQLite.

## How it works

1. **Upload your resume** (`.txt` or `.pdf`) on the registration screen.
   `resume_parser.py` extracts your name, email, phone, education,
   experience, skills, and interests using regex + a curated keyword
   vocabulary (`resources/skills.json`, `resources/interests.json`).
2. The extracted details **pre-fill the registration form**. Fields the
   parser wasn't confident about are highlighted in orange so you can
   review and correct them before saving — nothing is saved until you
   click **Register**.
3. Once registered, **Career Compass scores every career** in
   `database/careers.csv` against your profile (skills, interests,
   education, experience, career goal) using weighted sub-scores
   (`recommendation.py`).
4. For any recommended career you can generate a **learning roadmap**
   (3 stages: Foundations → Core Skills → Advanced) and a full
   **career analysis report** (TXT + JSON), both saved to disk.

## Project structure

```
CareerCompass/
├── assets/                # icons/images (UI, currently empty placeholders)
├── database/
│   ├── careers.csv        # career dataset (skills/interests/salary/etc.)
│   └── schema.sql         # SQLite schema
├── logs/                  # rotating application log
├── reports/               # generated career analysis reports (.txt/.json)
├── resources/
│   ├── skills.json            # vocabulary used to scan resumes for skills
│   ├── interests.json         # vocabulary used to scan resumes for interests
│   └── learning_resources.json# study links per skill, used in roadmaps/reports
├── resumes/               # copies of uploaded resumes
├── roadmaps/              # generated roadmap text exports
├── auth.py                # registration / login (SHA-256 password hashing)
├── config.py              # all paths, weights, and constants
├── database.py            # SQLite gateway (Users, Careers, Recommendations, ...)
├── logger.py              # rotating file + console logging
├── main.py                # entry point
├── models.py              # User / Career domain classes
├── recommendation.py      # weighted compatibility scoring engine
├── report.py              # TXT + JSON report generation
├── resume_parser.py       # resume (.txt/.pdf) -> profile extraction
├── roadmap.py             # 3-stage roadmap generation + file export
├── ui.py                  # Tkinter screens (Login, Register, Dashboard, ...)
├── utils.py                # generic file/string helpers
├── validator.py           # field validation rules
├── sample_resume.txt      # a ready-made resume to try the app with
├── test_config.py
├── test_models.py
└── test_resume.py
```

## Setup

```bash
pip install -r requirements.txt
python main.py
```

On first run, the SQLite database is created automatically and seeded
from `database/careers.csv`.

### Try it immediately

On the login screen, click **"Create a new account (upload resume)"**,
then **"Upload Resume"** and pick `sample_resume.txt` from the project
folder to see the form auto-fill.

## Running the tests

```bash
python -m unittest test_config.py test_models.py test_resume.py -v
```

## Notes

- Resume parsing is intentionally rule-based (regex + keyword
  matching), not machine-learning based, so its behavior is transparent
  and easy to explain/extend — e.g. add more terms to
  `resources/skills.json` to widen what it can recognize.
- PDF resumes are read with `pypdf`; plain-text resumes need no extra
  dependency.
- The recommendation engine's weights (skills/interests/education/
  experience/career goal) live in `config.py` under `Config.WEIGHTS`.

## React web interface

Install dependencies from the repository root:

    python -m pip install -r requirements.txt
    npm ci --prefix web

Run `python web_app.py` and open http://127.0.0.1:5050.
Try `sample/sample_resume.txt`, review the imported profile, then select
**Find career matches**. Expand a match to see its roadmap and resources.

The local web app runs in guest mode and reads the existing career CSV.
It uses the same Python parser, recommendation engine and roadmap generator
as the desktop app. Desktop accounts and reports are separate from this web flow.

The home page links to career exploration, signup and login. Web accounts use
a separate SQLite database under the ignored instance directory. Passwords
are stored as scrypt hashes. Sessions end on server restart unless a stable
CAREER_COMPASS_SECRET_KEY is configured. Set CAREER_COMPASS_HTTPS=1 when
serving behind HTTPS to require secure session cookies.

Signed-in users can choose a target career from their saved matches and
track roadmap topics. Progress is stored with their account and survives
reloading or rerunning an assessment. Switching targets starts a new checklist.
