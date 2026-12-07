import os

import streamlit as st
from groq import Groq

import tools
from runner import AgentRun

MAX_RUNS_PER_SESSION = 5
TASK = ("Compare every job post with my CV, rank them from best to worst fit, "
        "and save the ranked shortlist.")
ICONS = {"step": "🔁", "think": "🧠 THINK", "act": "🔧 ACT", "observe": "👁️ OBSERVE",
         "final": "✅ FINAL", "stop": "⛔ STOP"}

st.set_page_config(page_title="Kareer", page_icon="🧭", layout="centered")
st.title("🧭 Kareer")
st.caption("Your CV vs. every job post, ranked. You approve before anything is saved.")

st.markdown("""
<style>
#MainMenu, footer, header {visibility: hidden;}
.block-container {padding-top: 2rem; max-width: 820px;}
div.stButton > button {border-radius: 10px; font-weight: 600;}
</style>
""", unsafe_allow_html=True)

def get_key():
    try:
        if st.secrets.get("GROQ_API_KEY"):
            return st.secrets["GROQ_API_KEY"]
    except Exception:
        pass
    return os.getenv("GROQ_API_KEY") or st.session_state.get("user_key", "")

def get_model():
    try:
        if st.secrets.get("GROQ_MODEL"):
            return st.secrets["GROQ_MODEL"]
    except Exception:
        pass
    return os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")

with st.sidebar:
    st.header("Data the agent can see")
    with st.expander("cv.txt (sample)"):
        st.text(tools.read_file("cv.txt"))
    for name in tools.list_job_posts().splitlines()[1:]:
        with st.expander(name):
            st.text(tools.read_file(name))
    if not get_key():
        st.text_input("Groq API key", type="password", key="user_key",
                      help="Used only for this session, never stored.")

ss = st.session_state
ss.setdefault("run", None)
ss.setdefault("log", [])
ss.setdefault("runs", 0)
ss.setdefault("saved", None)

def render(ev):
    t = ev["type"]
    text = ev.get("text", "")
    if t == "approval":
        return          
    if t == "step":
        st.divider()
    elif t == "think":
        st.info(f"🧠 **Think:** {text}")
    elif t == "act":
        st.code(f"ACT  {text}", language="python")
    elif t == "observe":
        st.caption(f"👁️ Observe: {text[:200]}")
    elif t == "final":
        st.success(text)
    elif t == "stop":
        st.error(text)

def consume(gen):
    for ev in gen:
        ss.log.append(ev)
        render(ev)
        if ev["type"] == "approval":
            ss.awaiting = ev

if st.button("▶ Run agent", type="primary", disabled=ss.run is not None and not ss.run.done):
    if ss.runs >= MAX_RUNS_PER_SESSION:
        st.error("Run limit reached for this session. Refresh to start a new session.")
    elif not get_key():
        st.error("Add a Groq API key in the sidebar.")
    else:
        ss.runs += 1
        ss.log, ss.saved, ss.awaiting = [], None, None
        ss.run = AgentRun(Groq(api_key=get_key()), TASK, get_model())
        st.subheader("Step log")
        consume(ss.run.advance())
elif ss.run is not None:
    st.subheader("Step log")
    for ev in ss.log:
        render(ev)

run = ss.run
if run is not None and run.pending is not None:
    _, name, args = run.pending
    st.warning(f"**Approval need:** the agent wants to run `{name}`.")
    st.markdown(args.get("ranked_text", ""))
    c1, c2, _ = st.columns([1, 1, 4])
    decision = None
    if c1.button("✅ Approve"):
        decision = True
    if c2.button("❌ Deny"):
        decision = False
    if decision is not None:
        if decision:
            ss.saved = args.get("ranked_text", "")
        st.subheader("Step log (continued)")
        consume(run.advance(decision))
        st.rerun()

if ss.saved:
    st.success("Shortlist saved.")
    st.download_button("⬇ Download shortlist.md", ss.saved, file_name="shortlist.md")
