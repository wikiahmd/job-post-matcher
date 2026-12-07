"""Per-session tools for the web app.

Same three tools as tools.py, but they work on the data a visitor uploaded (held in memory)
instead of files on disk, so two visitors never see each other's data.
"""
import os
import re


def slug(text: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9]+", "_", text).strip("_").lower()
    return s[:40] or "job"


class Workspace:
    CV_NAME = "cv.txt"

    def __init__(self, cv_text: str, jobs):
        """jobs: list of (title, text)."""
        self.cv_text = cv_text
        self.jobs = {}
        for i, (title, text) in enumerate(jobs, 1):
            self.jobs[f"job{i}_{slug(title)}.txt"] = f"JOB TITLE: {title}\n\n{text}"
        self.shortlist = None

    def list_job_posts(self) -> str:
        if not self.jobs:
            return "No job posts available."
        return "Job posts:\n" + "\n".join(self.jobs)

    def read_file(self, path: str) -> str:
        try:
            name = os.path.basename(str(path).strip())
            if name.lower() in ("cv.txt", "cv", "resume.txt", "resume"):
                return self.cv_text
            for key, text in self.jobs.items():
                if name.lower() in (key.lower(), key.lower().removesuffix(".txt")):
                    return text
            return (f"ERROR: file '{name}' not found. Valid names: {self.CV_NAME}, "
                    + ", ".join(self.jobs))
        except Exception as e:
            return f"ERROR reading file: {e}"

    def save_shortlist(self, ranked_text: str) -> str:
        """RISKY: needs human approval (enforced by the runner)."""
        if not str(ranked_text).strip():
            return "ERROR: ranked_text is empty."
        self.shortlist = str(ranked_text).strip()
        return "Report saved."

    def functions(self):
        return {"list_job_posts": self.list_job_posts,
                "read_file": self.read_file,
                "save_shortlist": self.save_shortlist}
