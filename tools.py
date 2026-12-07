"""Tools for the JOb Post Matcher agent.

Every tool returns a STRING and never raises, so one bad call can't crash the loop.
The LLM sees error text and can recover.
"""
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
JOBS_DIR = os.path.join(BASE_DIR, "jobs")
CV_PATH = os.path.join(BASE_DIR, "cv.txt")
SHORTLIST_PATH = os.path.join(BASE_DIR, "shortlist.md")

def list_job_posts() -> str:
    """Return the job post filenames in the jobs/ folder."""
    try:
        files = sorted(f for f in os.listdir(JOBS_DIR) if f.endswith(".txt"))
        if not files:
            return "No job posts found in jobs/."
        return "Job posts:\n" + "\n".join(files)
    except Exception as e:
        return f"ERROR listing job posts: {e}"


def read_file(path: str) -> str:
    """Read a job post (from jobs/) or the CV (cv.txt). Nothing else is allowed."""
    try:
        name = os.path.basename(str(path).strip())
        if name == "cv.txt":
            target = CV_PATH
        else:
            target = os.path.join(JOBS_DIR, name)

        real = os.path.realpath(target)
        allowed = real == os.path.realpath(CV_PATH) or \
            real.startswith(os.path.realpath(JOBS_DIR) + os.sep)
        if not allowed:
            return "ERROR: access denied. Only cv.txt and files in jobs/ can be read."
        if not os.path.isfile(real):
            return f"ERROR: file '{name}' not found. Call list_job_posts to see valid names."
        with open (real, "r", encoding="utf-8") as f:
            return f.read()
    except Exception as e:
        return f"ERROR reading file: {e}"


def save_shortlist(ranked_text: str) -> str:
    """Write the ranked shortlist.md. RISKY: needs human approval."""
    try:
        if not str(ranked_text).strip():
            return "ERROR: ranked_text is empty."
        with open(SHORTLIST_PATH, "w", encoding="utf-8") as f:
            f.write(str(ranked_text).strip() + "\n")
        return f"Saved shortlist to {os.path.basename(SHORTLIST_PATH)}."
    except Exception as e:
        return f"ERROR saving shortlist: {e}"