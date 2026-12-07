"""Job Post Matcher: a small AI agent using a think -> act -> observe the loop (Groq)."""
import json
import os
import sys

from dotenv import load_dotenv
from groq import Groq

import tools

load_dotenv()

MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
MAX_STEPS = 12
RISKY = {"save_shortlist"}

SYSTEM_PROMPT = """You are a job-matching assistant for a final-year CS student.
Your job: compare job posts in the jobs/ folder against the student's C (cv.txt)
and save a ranked shortlist. 

Work in this order:
1. Call list_job_posts.
2. Call read_file on cv.txt once.
3. Call read_file on EACH job post once. Never read the same file twice.
4. Rank the jobs from best to worst fit. Be honest; do not inflate the scores.
    missing skills, and a one-line reason. Be honest; do not inflate scores.
5. Call save_shortlist ONCE with the ranking written as Markdown.
6. After it is saved (or denied), reply with a short final summary and stop.

Only use information from the files. If a tool returns an ERROR, read it and fix your call."""

TOOL_FUNCTIONS = {
    "list_job_posts": tools.list_job_posts,
    "read_file": tools.read_file,
    "save_shortlist": tools.save_shortlist,
}

TOOL_SCHEMAS = [
    {"type": "function", "function": {
        "name": "list_job_posts",
        "description": "List the filenames of all job posts in the jobs/ folder. Takes no arguments.",
        "parameters": {"type": "object", "properties": {}},
    }},
    {"type": "function", "function": {
        "name": "read_file",
        "description": "Read the full text of one job post (e.g 'backend_intern.txt) or the Cv ('cv.txt).",
        "parameters": {"type": "object",
                       "properties": {"path": {"type": "string",
                                               "description": "Filename, e.g. 'cv.txt' or 'ml_intern.txt'"}},
                                               "required": ["path"]},
    }},
    {"type": "function", "function": {
        "name": "save_shortlist",
        "description": "Save the final ranked shortlist (Markdown) to shortlist.md. Needs human approval. Call once, at the end.",
        "parameters": {"type": "object",
                       "properties": {"ranked_text": {"text": "string",
                                                      "description": "The full ranked shortlist in Markdown."}},
                        "required": ["ranked_text"]},
    }},
]


def human_approval(name: str, args: dict) -> bool:
    """Human-in-the-loop gate. Shows exactly what will happen before it happens."""
    print("\n" + "!" * 60)
    print(f"APPROVAL NEEDED: the agent wants to run '{name}")
    for k, v in args.items():
        print(f"--- {k} ---\n{v}")
    print("!" * 60)
    return input("Approve? (y/n): ").strip().lower() in ("y", "yes")

def run_agent(client, task: str) -> None:
    messages = [{"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": task}]
    seen_calls = set()

    for step in range(1, MAX_STEPS + 1):
        print(f"\n===== [Step {step}/{MAX_STEPS}] =====")

        try:
            response = client.chat.completions.create(
                model=MODEL, messages=messages, tools=TOOL_SCHEMAS,
                tool_choice="auto", temperature=0,
            )
        except Exception as e:
            print(f"[THINK] API/tool-call error: {e}")
            if "tool_use_failed" not in str(e):
                print("[STOP] Non-recoverable API error, halting.")
                return
            messages.append({"role": "user", "content":
                            "Your last tool call was malformed. Retry with valid JSON arguments."})
            continue

        msg = response.choices[0].message
        print(f"[THINK] {msg.content.strip() if msg.content else '(no text, going straight to a tool)'}")

        if not msg.tool_calls:
            print("\n===== FINAL ANSWER =====")
            print(msg.content)
            return

        messages.append({
            "role": "assistant",
            "content": msg.content or "",
            "tool_calls": [{"id": tc.id, "type": "function",
                            "function": {"name": tc.function.name,
                                        "arguments": tc.function.arguments or "{}"}}
                                        for tc in msg.tool_calls]
        })

        for tc in msg.tool_calls:
            name = tc.function.name

            try:
                args = json.loads(tc.function.arguments or "{}")
                if not isinstance(args, dict):
                    raise ValueError("arguments must be a JSON object")
            except Exception as e:
                result = f"ERROR: could not parse arguments ({e})."
                print(f"[ACT] {name} (bad arguments)")
                print(f"[OBSERVE] {result}")
                messages.append({"role": "tool", "tool_call_id": tc.id, "content": result})
                continue
            shown = {k: (v if len(str(v)) < 80 else str(v)[:77] + "...") for k, v in args.items()}
            print(f"[ACT] {name}({shown})")

            key = (name, json.dumps(args, sort_keys=True))
            if name not in RISKY and key in seen_calls:
                result = "You already made this exact call. Use the earlier result and move on."
            elif name not in TOOL_FUNCTIONS:
                result = f"ERROR: unknown tool '{name}'. Valid tools: {', '.join(TOOL_FUNCTIONS)}."
            elif name in RISKY and not human_approval(name, args):
                result = "DENIED by the human. Do not retry. Briefly say what was not saved and stop."
            else:
                try:
                    result = TOOL_FUNCTIONS[name](**args)
                except TypeError as e:
                    result = f"ERROR: wrong arguments for {name}: {e}"
                except Exception as e:
                    result = f"ERROR: {e}"
            seen_calls.add(key)

            preview = result if len(result) < 400 else result[:400] + f">>>[{len(result)} chars total]"
            print(f"[OBSERVE] {preview}")
            messages.append({"role": "tool", "tool_call_id": tc.id, "content": result})

    print(f"\n[STOP] Step limit 9{MAX_STEPS}) reached: Agent halted.")


def main():
    key = os.getenv("GROQ_API_KEY")
    if not key:
        sys.exit("Missing GROQ_API_KEY.")
    task = ("Compare every job post with my CV, rank them from best to worst fit, "
            "and save the ranked shortlist.")
    run_agent(Groq(api_key=key), task)

if __name__ == "__main__":
    main()