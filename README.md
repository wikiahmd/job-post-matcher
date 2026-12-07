# Job Post Matcher Agent

A small AI agent (Python + Groq) that reads job posts, comparks them with a CV,
ranks them, and saves a shortlist, only after a human approves.

## How it works
Think -> Act -> Observe loop written by hand in `agent.py`
1. **THINK**: the LLM (`llm-3.3-70b-versatile`) decides the next step.
2. **ACT**: my code runs the chosen tool from `tools.py`
3. **OBSERVE**: the result goes back to the LLM. Repeat until done.

**Tools** (`tools.py`): `list_job_posts`, `read_file`, `save_shortlist`.

**Safety**
- Step limit: `MAX_STEPS = 12`.
- Human approval vefore `save_shortlist` (the `RISKY` set in `agent.py`).
- `read_file` can only open `cv.txt` and files inside `jobs/`.
- Every step is printed as THINK / ACT / OBSERVE.
- API key lives in `.env`, never in the code.

## Run
```bash
pip install - r requirements.txt
python agent.py
```
Answer `y` at the approval prompt to save `shortlist.md`, or `n` to see the agent handle a denial.

## Use your own data
- Replace `cv.txt` with your CV as plain text.
- Add or edit `.txt` with job posts in `jobs/`.