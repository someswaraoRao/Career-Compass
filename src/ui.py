"""
ui.py
=====
Tkinter desktop interface for Career Compass.

Design decision:
    A single CareerCompassApp (tk.Tk subclass) owns a container frame and
    swaps between Screen subclasses (Splash, Login, Register, Dashboard,
    Profile, Recommendations, Roadmap, ReportViewer) -- the classic
    "multi-frame Tkinter app" pattern. Each screen only knows how to
    render itself and call back into the App's shared managers
    (AuthenticationManager, DatabaseManager, RecommendationEngine, etc).
    This keeps navigation logic in one place and screens loosely coupled.

    RegisterScreen additionally supports "Upload Resume" -- the resume is
    parsed by ResumeParser and used to PRE-FILL the same form fields the
    student would otherwise type by hand. Nothing is saved until the
    student reviews/edits the fields and clicks Register, per the
    "auto-fill, then confirm" design the student is always in control of.
"""

from __future__ import annotations
import os
import shutil
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from typing import Optional, List

from src.config import Config
from src.database import DatabaseManager, DatabaseError
from src.auth import AuthenticationManager
from src.recommendation import RecommendationEngine, RecommendationResult
from src.roadmap import RoadmapGenerator
from src.report import ReportGenerator
from src.resume_parser import ResumeParser, ResumeParseError
from src.validator import ValidationManager
from src.models import Career
from src.logger import LoggerManager

BG_COLOR = "#101820"
ACCENT_COLOR = "#00A8E8"
CARD_COLOR = "#1B2733"
TEXT_COLOR = "#F1F1F1"
MUTED_COLOR = "#9AA5B1"
WARN_COLOR = "#E8A100"


class CareerCompassApp(tk.Tk):
    """Root application window; owns shared managers and screen navigation."""

    def __init__(self):
        super().__init__()
        self.title(f"{Config.APP_NAME} - Resume-Based Career Guidance")
        self.geometry("1000x680")
        self.minsize(900, 600)
        self.configure(bg=BG_COLOR)

        self.logger = LoggerManager()
        self.logger.log_app_start()

        try:
            self.db = DatabaseManager()
        except DatabaseError as exc:
            messagebox.showerror("Fatal Database Error", str(exc))
            self.destroy()
            return

        self.auth = AuthenticationManager(self.db)
        self.engine = RecommendationEngine()
        self.roadmap_gen = RoadmapGenerator()
        self.report_gen = ReportGenerator(self.roadmap_gen)
        self.resume_parser = ResumeParser()

        # Shared session state
        self.current_recommendations: List[RecommendationResult] = []
        self.selected_career: Optional[Career] = None

        self._container = tk.Frame(self, bg=BG_COLOR)
        self._container.pack(fill="both", expand=True)

        self._screens: dict = {}
        for ScreenClass in (
            SplashScreen, LoginScreen, RegisterScreen, DashboardScreen,
            ProfileScreen, RecommendationScreen, RoadmapScreen, ReportScreen,
        ):
            screen = ScreenClass(self._container, self)
            self._screens[ScreenClass.__name__] = screen
            screen.place(relx=0, rely=0, relwidth=1, relheight=1)

        self.show_screen("SplashScreen")
        self.after(1500, lambda: self.show_screen("LoginScreen"))

        self.protocol("WM_DELETE_WINDOW", self._on_exit)

    def show_screen(self, name: str) -> None:
        screen = self._screens[name]
        if hasattr(screen, "on_show"):
            screen.on_show()
        screen.tkraise()

    def _on_exit(self) -> None:
        self.logger.info("Application closed by user.")
        self.destroy()


class BaseScreen(tk.Frame):
    """Common styling helpers shared by every screen."""

    def __init__(self, parent, app: CareerCompassApp):
        super().__init__(parent, bg=BG_COLOR)
        self.app = app

    def title_label(self, text: str, **kwargs) -> tk.Label:
        return tk.Label(
            self, text=text, font=("Segoe UI", 22, "bold"),
            bg=BG_COLOR, fg=TEXT_COLOR, **kwargs
        )

    def subtitle_label(self, text: str, **kwargs) -> tk.Label:
        return tk.Label(
            self, text=text, font=("Segoe UI", 11), bg=BG_COLOR, fg=MUTED_COLOR, **kwargs
        )

    def styled_button(self, text: str, command, **kwargs) -> tk.Button:
        return tk.Button(
            self, text=text, command=command, font=("Segoe UI", 11, "bold"),
            bg=ACCENT_COLOR, fg="white", activebackground="#0087BD",
            relief="flat", padx=16, pady=8, cursor="hand2", **kwargs
        )

    def nav_bar(self, back_target: Optional[str] = None) -> tk.Frame:
        bar = tk.Frame(self, bg=BG_COLOR)
        if back_target:
            tk.Button(
                bar, text="< Back", command=lambda: self.app.show_screen(back_target),
                bg=CARD_COLOR, fg=TEXT_COLOR, relief="flat", padx=10, pady=4, cursor="hand2"
            ).pack(side="left", padx=5)
        tk.Button(
            bar, text="Logout", command=self._logout,
            bg=CARD_COLOR, fg=TEXT_COLOR, relief="flat", padx=10, pady=4, cursor="hand2"
        ).pack(side="right", padx=5)
        tk.Button(
            bar, text="Exit", command=self.app._on_exit,
            bg="#8B1E1E", fg="white", relief="flat", padx=10, pady=4, cursor="hand2"
        ).pack(side="right", padx=5)
        return bar

    def _logout(self) -> None:
        self.app.auth.logout()
        self.app.show_screen("LoginScreen")


# =========================================================================
# Splash Screen
# =========================================================================
class SplashScreen(BaseScreen):
    def __init__(self, parent, app):
        super().__init__(parent, app)
        tk.Label(
            self, text="COMPASS", font=("Segoe UI", 40, "bold"),
            bg=BG_COLOR, fg=ACCENT_COLOR,
        ).pack(expand=True, anchor="center", pady=(220, 0))
        tk.Label(
            self, text=f"{Config.APP_NAME} -- Resume-Based Career Guidance",
            font=("Segoe UI", 13), bg=BG_COLOR, fg=MUTED_COLOR,
        ).pack()


# =========================================================================
# Login Screen
# =========================================================================
class LoginScreen(BaseScreen):
    def __init__(self, parent, app):
        super().__init__(parent, app)
        card = tk.Frame(self, bg=CARD_COLOR, padx=40, pady=40)
        card.place(relx=0.5, rely=0.45, anchor="center")

        tk.Label(card, text=Config.APP_NAME, font=("Segoe UI", 20, "bold"),
                 bg=CARD_COLOR, fg=TEXT_COLOR).grid(row=0, column=0, columnspan=2, pady=(0, 20))

        tk.Label(card, text="Email", bg=CARD_COLOR, fg=MUTED_COLOR).grid(row=1, column=0, sticky="w")
        self.email_entry = tk.Entry(card, width=32, font=("Segoe UI", 11))
        self.email_entry.grid(row=2, column=0, columnspan=2, pady=(0, 10))

        tk.Label(card, text="Password", bg=CARD_COLOR, fg=MUTED_COLOR).grid(row=3, column=0, sticky="w")
        self.password_entry = tk.Entry(card, width=32, font=("Segoe UI", 11), show="*")
        self.password_entry.grid(row=4, column=0, columnspan=2, pady=(0, 20))

        self.styled_button("Login", self._login).grid(row=5, column=0, columnspan=2, sticky="ew")
        tk.Button(
            card, text="Create a new account (upload resume)",
            command=lambda: app.show_screen("RegisterScreen"),
            bg=CARD_COLOR, fg=ACCENT_COLOR, relief="flat", cursor="hand2",
        ).grid(row=6, column=0, columnspan=2, pady=(10, 0))

    def on_show(self) -> None:
        self.email_entry.delete(0, tk.END)
        self.password_entry.delete(0, tk.END)

    def _login(self) -> None:
        email = self.email_entry.get()
        password = self.password_entry.get()
        success, user, message = self.app.auth.login(email, password)
        if success:
            self.app.show_screen("DashboardScreen")
        else:
            messagebox.showerror("Login Failed", message)


# =========================================================================
# Registration Screen (resume upload auto-fills this form)
# =========================================================================
class RegisterScreen(BaseScreen):
    def __init__(self, parent, app):
        super().__init__(parent, app)
        self.nav_bar_frame = tk.Frame(self, bg=BG_COLOR)
        self.nav_bar_frame.pack(fill="x")
        tk.Button(
            self.nav_bar_frame, text="< Back to Login",
            command=lambda: app.show_screen("LoginScreen"),
            bg=CARD_COLOR, fg=TEXT_COLOR, relief="flat", padx=10, pady=4, cursor="hand2",
        ).pack(side="left", padx=10, pady=10)

        self.title_label("Create Your Profile").pack(pady=(0, 4))
        self.subtitle_label(
            "Upload your resume to auto-fill the fields below, then review and edit before registering."
        ).pack(pady=(0, 8))

        upload_bar = tk.Frame(self, bg=BG_COLOR)
        upload_bar.pack(pady=(0, 6))
        self.styled_button("Upload Resume (.txt / .pdf)", self._upload_resume).pack(side="left", padx=6)
        self.resume_status_label = tk.Label(
            upload_bar, text="No resume uploaded yet.", bg=BG_COLOR, fg=MUTED_COLOR
        )
        self.resume_status_label.pack(side="left", padx=10)

        canvas = tk.Canvas(self, bg=BG_COLOR, highlightthickness=0)
        scrollbar = ttk.Scrollbar(self, orient="vertical", command=canvas.yview)
        form = tk.Frame(canvas, bg=BG_COLOR)
        form.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=form, anchor="nw", width=650)
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side="left", fill="both", expand=True, padx=(150, 0))
        scrollbar.pack(side="right", fill="y")

        self.fields = {}
        self.field_labels = {}
        field_defs = [
            ("name", "Full Name"), ("email", "Email"), ("phone", "Phone Number"),
            ("age", "Age"), ("gender", "Gender"), ("education", "Education Level"),
            ("degree", "Degree"), ("college", "College"), ("graduation_year", "Graduation Year"),
            ("experience", "Experience (years)"),
            ("skills", "Skills (comma separated)"),
            ("interests", "Interests (comma separated)"),
            ("preferred_industry", "Preferred Industry"),
            ("location", "Location"), ("password", "Password"),
        ]
        for i, (key, label) in enumerate(field_defs):
            lbl = tk.Label(form, text=label, bg=BG_COLOR, fg=MUTED_COLOR)
            lbl.grid(row=i, column=0, sticky="w", pady=4, padx=5)
            entry = tk.Entry(form, width=45, font=("Segoe UI", 10),
                              show="*" if key == "password" else "")
            entry.grid(row=i, column=1, pady=4, padx=5)
            self.fields[key] = entry
            self.field_labels[key] = lbl

        self.styled_button("Register", self._register).pack(pady=15)

    def on_show(self) -> None:
        for entry in self.fields.values():
            entry.delete(0, tk.END)
        for lbl in self.field_labels.values():
            lbl.config(fg=MUTED_COLOR)
        self.resume_status_label.config(text="No resume uploaded yet.", fg=MUTED_COLOR)

    # ------------------------------------------------------------------
    # Resume upload
    # ------------------------------------------------------------------
    def _upload_resume(self) -> None:
        file_path = filedialog.askopenfilename(
            title="Select your resume",
            filetypes=[("Resume files", "*.txt *.pdf"), ("All files", "*.*")],
        )
        if not file_path:
            return

        is_valid, message = ValidationManager.validate_resume_file(file_path)
        if not is_valid:
            messagebox.showerror("Invalid Resume", message)
            return

        try:
            parsed = self.app.resume_parser.parse(file_path)
        except ResumeParseError as exc:
            messagebox.showerror("Resume Parsing Failed", str(exc))
            return

        self._save_resume_copy(file_path)
        self._fill_form_from_parsed(parsed)

        if parsed.warnings:
            self.resume_status_label.config(
                text=f"Parsed with {len(parsed.warnings)} item(s) needing review (highlighted below).",
                fg=WARN_COLOR,
            )
            messagebox.showinfo(
                "Resume Parsed",
                "Your resume was parsed and the form below has been pre-filled.\n\n"
                "Please review the highlighted fields:\n- " + "\n- ".join(parsed.warnings),
            )
        else:
            self.resume_status_label.config(text="Resume parsed successfully.", fg=ACCENT_COLOR)
            messagebox.showinfo("Resume Parsed", "Your resume was parsed and the form has been pre-filled.")

    @staticmethod
    def _save_resume_copy(file_path: str) -> str:
        """Copies the uploaded resume into resumes/ for record-keeping."""
        Config.ensure_directories()
        filename = os.path.basename(file_path)
        dest = os.path.join(Config.RESUME_DIR, filename)
        base, ext = os.path.splitext(dest)
        counter = 1
        while os.path.exists(dest):
            dest = f"{base}_{counter}{ext}"
            counter += 1
        shutil.copy2(file_path, dest)
        return dest

    def _fill_form_from_parsed(self, parsed) -> None:
        profile = parsed.to_profile_dict()
        text_values = {
            "name": profile["name"],
            "email": profile["email"],
            "phone": profile["phone"],
            "education": profile["education"],
            "degree": profile["degree"],
            "college": profile["college"],
            "graduation_year": profile["graduation_year"] or "",
            "experience": profile["experience"] or "",
            "skills": ", ".join(profile["skills"]),
            "interests": ", ".join(profile["interests"]),
        }
        for key, value in text_values.items():
            entry = self.fields[key]
            entry.delete(0, tk.END)
            if value:
                entry.insert(0, str(value))

        # Mark fields the parser flagged as uncertain (in warnings) with a
        # highlighted label so the student knows exactly what to check.
        uncertain_keys = []
        for warning in parsed.warnings:
            if "name" in warning.lower():
                uncertain_keys.append("name")
            if "email" in warning.lower():
                uncertain_keys.append("email")
            if "phone" in warning.lower():
                uncertain_keys.append("phone")
            if "education" in warning.lower():
                uncertain_keys.append("education")
            if "skill" in warning.lower():
                uncertain_keys.append("skills")
            if "interest" in warning.lower():
                uncertain_keys.append("interests")

        for key, lbl in self.field_labels.items():
            lbl.config(fg=WARN_COLOR if key in uncertain_keys else ACCENT_COLOR if key in text_values else MUTED_COLOR)

    # ------------------------------------------------------------------
    # Registration
    # ------------------------------------------------------------------
    def _register(self) -> None:
        skills = [s.strip() for s in self.fields["skills"].get().split(",") if s.strip()]
        interests = [i.strip() for i in self.fields["interests"].get().split(",") if i.strip()]

        # Career goal is no longer typed by the user -- it's derived from
        # their skills/interests against the seeded careers, so it still
        # feeds into future recommendation scoring without extra input.
        try:
            careers = self.app.db.get_all_careers()
            suggested_goal = self.app.engine.suggest_career_goal(skills, interests, careers)
        except Exception:
            suggested_goal = ""

        profile = {
            "name": self.fields["name"].get(),
            "email": self.fields["email"].get(),
            "phone": self.fields["phone"].get(),
            "age": self.fields["age"].get() or 0,
            "gender": self.fields["gender"].get(),
            "education": self.fields["education"].get(),
            "degree": self.fields["degree"].get(),
            "college": self.fields["college"].get(),
            "graduation_year": self.fields["graduation_year"].get() or 0,
            "experience": self.fields["experience"].get() or 0,
            "skills": skills,
            "interests": interests,
            "preferred_industry": self.fields["preferred_industry"].get(),
            "career_goal": suggested_goal,
            "location": self.fields["location"].get(),
        }
        password = self.fields["password"].get()

        success, errors = self.app.auth.register(profile, password)
        if success:
            messagebox.showinfo(
                "Success",
                f"Account created! Based on your skills and interests, we've set your "
                f"career goal to: {suggested_goal}\n\nYou are now logged in.",
            )
            self.app.show_screen("DashboardScreen")
        else:
            messagebox.showerror("Registration Failed", "\n".join(errors))


# =========================================================================
# Dashboard Screen
# =========================================================================
class DashboardScreen(BaseScreen):
    def __init__(self, parent, app):
        super().__init__(parent, app)
        self.nav_bar().pack(fill="x")
        self.welcome_label = self.title_label("Welcome!")
        self.welcome_label.pack(pady=(30, 5))
        self.subtitle_label("What would you like to do today?").pack(pady=(0, 30))

        btn_frame = tk.Frame(self, bg=BG_COLOR)
        btn_frame.pack()

        profile_btn = tk.Button(
            btn_frame, text="View / Edit My Profile",
            command=lambda: app.show_screen("ProfileScreen"),
            font=("Segoe UI", 11, "bold"), bg=ACCENT_COLOR, fg="white",
            activebackground="#0087BD", relief="flat", padx=16, pady=8, cursor="hand2",
        )
        profile_btn.grid(row=0, column=0, padx=10, pady=10, ipadx=20)

        rec_btn = tk.Button(
            btn_frame, text="Get Career Recommendations",
            command=self._go_recommendations,
            font=("Segoe UI", 11, "bold"), bg=ACCENT_COLOR, fg="white",
            activebackground="#0087BD", relief="flat", padx=16, pady=8, cursor="hand2",
        )
        rec_btn.grid(row=0, column=1, padx=10, pady=10, ipadx=10)

    def on_show(self) -> None:
        user = self.app.auth.current_user
        if user:
            self.welcome_label.config(text=f"Welcome, {user.name}!")

    def _go_recommendations(self) -> None:
        self.app.show_screen("RecommendationScreen")


# =========================================================================
# Profile Screen
# =========================================================================
class ProfileScreen(BaseScreen):
    def __init__(self, parent, app):
        super().__init__(parent, app)
        self.nav_bar("DashboardScreen").pack(fill="x")
        self.title_label("Your Profile").pack(pady=(10, 20))
        self.info_text = tk.Text(
            self, width=90, height=25, bg=CARD_COLOR, fg=TEXT_COLOR,
            font=("Consolas", 10), relief="flat", padx=15, pady=15,
        )
        self.info_text.pack(padx=40, pady=10, fill="both", expand=True)
        self.info_text.config(state="disabled")

    def on_show(self) -> None:
        user = self.app.auth.current_user
        self.info_text.config(state="normal")
        self.info_text.delete("1.0", tk.END)
        if user:
            profile = user.to_dict()
            for key, value in profile.items():
                label = key.replace("_", " ").title()
                if isinstance(value, list):
                    value = ", ".join(value) or "None"
                self.info_text.insert(tk.END, f"{label:<20}: {value}\n")
        self.info_text.config(state="disabled")


# =========================================================================
# Recommendation Screen
# =========================================================================
class RecommendationScreen(BaseScreen):
    def __init__(self, parent, app):
        super().__init__(parent, app)
        self.nav_bar("DashboardScreen").pack(fill="x")
        self.title_label("Top Career Recommendations").pack(pady=(10, 10))

        self.tree = ttk.Treeview(
            self, columns=("compat", "category", "salary", "demand"),
            show="tree headings", height=14,
        )
        self.tree.heading("#0", text="Career")
        self.tree.heading("compat", text="Compatibility %")
        self.tree.heading("category", text="Category")
        self.tree.heading("salary", text="Avg. Salary")
        self.tree.heading("demand", text="Future Demand")
        self.tree.column("#0", width=220)
        self.tree.column("compat", width=120, anchor="center")
        self.tree.column("category", width=180)
        self.tree.column("salary", width=120, anchor="center")
        self.tree.column("demand", width=120, anchor="center")
        self.tree.pack(padx=30, pady=10, fill="both", expand=True)

        btn_frame = tk.Frame(self, bg=BG_COLOR)
        btn_frame.pack(pady=10)
        self.styled_button("View Roadmap for Selected Career", self._view_roadmap).pack(
            side="left", padx=10
        )
        self.styled_button("Generate Full Report", self._generate_report).pack(side="left", padx=10)

    def on_show(self) -> None:
        user = self.app.auth.current_user
        if not user:
            return
        try:
            careers = self.app.db.get_all_careers()
        except DatabaseError as exc:
            messagebox.showerror("Database Error", str(exc))
            return

        try:
            results = self.app.engine.recommend(user, careers)
        except Exception as exc:  # noqa: BLE001 -- surface any scoring error to the user
            self.app.logger.log_exception(f"Recommendation scoring failed: {exc}")
            messagebox.showerror(
                "Recommendation Error",
                "Something went wrong while calculating your recommendations.\n"
                f"Details: {exc}",
            )
            return
        self.app.current_recommendations = results

        try:
            self.app.db.save_recommendations(
                user.user_id,
                [{"career_id": r.career.career_id, "compatibility": r.compatibility} for r in results],
            )
        except DatabaseError as exc:
            self.app.logger.log_database_error(str(exc))

        self.tree.delete(*self.tree.get_children())
        for r in results:
            self.tree.insert(
                "", "end", iid=r.career.name, text=r.career.name,
                values=(f"{r.compatibility:.1f}%", r.career.category,
                        f"{r.career.average_salary:,.0f}", r.career.future_demand),
            )

    def _get_selected_result(self) -> Optional[RecommendationResult]:
        selection = self.tree.selection()
        if not selection:
            messagebox.showwarning("No Selection", "Please select a career from the list first.")
            return None
        name = selection[0]
        return next((r for r in self.app.current_recommendations if r.career.name == name), None)

    def _view_roadmap(self) -> None:
        result = self._get_selected_result()
        if not result:
            return
        self.app.selected_career = result.career
        self.app.show_screen("RoadmapScreen")

    def _generate_report(self) -> None:
        result = self._get_selected_result()
        if not result:
            return
        self.app.selected_career = result.career
        self.app.show_screen("ReportScreen")


# =========================================================================
# Roadmap Screen
# =========================================================================
class RoadmapScreen(BaseScreen):
    def __init__(self, parent, app):
        super().__init__(parent, app)
        self.nav_bar("RecommendationScreen").pack(fill="x")
        self.heading = self.title_label("Career Roadmap")
        self.heading.pack(pady=(10, 10))
        self.text = tk.Text(
            self, width=100, height=24, bg=CARD_COLOR, fg=TEXT_COLOR,
            font=("Consolas", 10), relief="flat", padx=15, pady=15,
        )
        self.text.pack(padx=30, pady=10, fill="both", expand=True)
        self.text.config(state="disabled")
        self.path_label = self.subtitle_label("")
        self.path_label.pack(pady=(0, 8))

    def on_show(self) -> None:
        career = self.app.selected_career
        if not career:
            return
        self.heading.config(text=f"Roadmap: {career.name}")
        stages = self.app.roadmap_gen.generate_roadmap(career)
        try:
            self.app.db.save_roadmap(career.career_id, stages)
        except DatabaseError as exc:
            self.app.logger.log_database_error(str(exc))

        user = self.app.auth.current_user
        user_name = user.name if user else "user"
        try:
            file_path = self.app.roadmap_gen.export_roadmap_to_file(career, stages, user_name)
            self.path_label.config(text=f"Saved to: {file_path}")
        except OSError as exc:
            self.app.logger.log_database_error(f"Could not export roadmap file: {exc}")

        self.text.config(state="normal")
        self.text.delete("1.0", tk.END)
        for stage in stages:
            self.text.insert(tk.END, f"{stage['stage_name']}\n", "header")
            for topic in stage["topics"]:
                self.text.insert(tk.END, f"   - {topic}\n")
            self.text.insert(tk.END, "\n")
        self.text.tag_config("header", foreground=ACCENT_COLOR, font=("Consolas", 11, "bold"))
        self.text.config(state="disabled")


# =========================================================================
# Report Viewer Screen
# =========================================================================
class ReportScreen(BaseScreen):
    def __init__(self, parent, app):
        super().__init__(parent, app)
        self.nav_bar("RecommendationScreen").pack(fill="x")
        self.title_label("Career Analysis Report").pack(pady=(10, 10))
        self.path_label = self.subtitle_label("")
        self.path_label.pack()
        self.text = tk.Text(
            self, width=100, height=24, bg=CARD_COLOR, fg=TEXT_COLOR,
            font=("Consolas", 9), relief="flat", padx=15, pady=15,
        )
        self.text.pack(padx=30, pady=10, fill="both", expand=True)
        self.text.config(state="disabled")

    def on_show(self) -> None:
        user = self.app.auth.current_user
        career = self.app.selected_career
        if not user or not career or not self.app.current_recommendations:
            return

        stages = self.app.roadmap_gen.generate_roadmap(career)
        try:
            paths = self.app.report_gen.generate_report(
                user, self.app.current_recommendations, career, stages
            )
            self.app.db.save_report_record(user.user_id, paths["txt_path"], "txt")
            self.app.db.save_report_record(user.user_id, paths["json_path"], "json")
        except (DatabaseError, OSError) as exc:
            messagebox.showerror("Report Error", str(exc))
            return

        self.path_label.config(text=f"Saved to: {paths['txt_path']}")
        with open(paths["txt_path"], "r", encoding="utf-8") as f:
            content = f.read()
        self.text.config(state="normal")
        self.text.delete("1.0", tk.END)
        self.text.insert(tk.END, content)
        self.text.config(state="disabled")


def launch_app() -> None:
    """Entry point used by main.py."""
    app = CareerCompassApp()
    app.mainloop()
