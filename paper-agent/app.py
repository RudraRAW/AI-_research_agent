import io
import os
import json
import time
import html
import streamlit as st
from pypdf import PdfReader
from dotenv import load_dotenv
from google import genai
from google.genai import types

try:
    from fpdf import FPDF
    HAS_PDF = True
except ImportError:
    HAS_PDF = False

# Lighter, faster model first. The app falls back to the next one if a model is busy.
MODELS = ["gemini-3.5-flash-lite", "gemini-3.8-flash", "gemini-3.7-flash"]
MAX_CHARS = 24000

load_dotenv()
client = genai.Client(
    api_key=os.getenv("GEMINI_API_KEY"),
    http_options=types.HttpOptions(timeout=30000),
)

st.set_page_config(page_title="Paper Desk", page_icon="📄", layout="wide")

# ---------- CSS (the look of the page) ----------
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700&display=swap');
html, body, [class*="css"] {font-family: 'Inter', sans-serif;}
.stApp {background: #F2F5F9;}
.block-container {padding-top: 1.5rem; max-width: 1100px;}
[data-testid="stSidebar"] {background: #FFFFFF;}
.header {background: linear-gradient(90deg, #14213D, #0B7A75); border-radius: 18px;
         padding: 26px 30px; margin-bottom: 16px;}
.header h1 {margin: 0; font-size: 2.2rem; color: #FFFFFF;}
.header p {margin: 6px 0 0 0; color: #DDF1EF; font-size: 1.05rem;}
.steps {display: flex; gap: 10px; margin-bottom: 18px; flex-wrap: wrap;}
.step {display: flex; align-items: center; gap: 8px; padding: 8px 16px; border-radius: 999px;
       background: #FFFFFF; border: 1px solid #D8E0EA; color: #5B6B82; font-weight: 600;}
.step span {width: 24px; height: 24px; border-radius: 50%; background: #D8E0EA; color: #14213D;
            display: grid; place-items: center; font-size: 0.8rem;}
.step.active {border-color: #0B7A75; color: #0B7A75;}
.step.active span {background: #0B7A75; color: #FFFFFF;}
.step.done {color: #1E8E5A;}
.step.done span {background: #1E8E5A; color: #FFFFFF;}
.card {background: #FFFFFF; border-radius: 14px; padding: 18px 20px; margin-bottom: 16px;
       border-top: 5px solid var(--c); box-shadow: 0 1px 4px rgba(20,33,61,0.10);
       transition: transform 0.15s, box-shadow 0.15s;}
.card:hover {transform: translateY(-3px); box-shadow: 0 6px 16px rgba(20,33,61,0.15);}
.card h3 {margin: 0 0 10px 0; color: var(--c); font-size: 1.1rem;}
.card ul {margin: 0; padding-left: 20px;}
.card li {margin-bottom: 8px; line-height: 1.5; color: #14213D;}
.summary {background: #DDF1EF; border-radius: 14px; padding: 18px 22px; margin: 14px 0;}
.summary h2 {margin: 0 0 4px 0; font-size: 1.5rem; color: #14213D;}
.meta {color: #5B6B82; margin-bottom: 10px;}
.stTabs [data-baseweb="tab"] {font-size: 1.05rem; padding: 10px 18px;}
.stButton > button[kind="primary"] {background: #0B7A75; border: 0; color: #FFFFFF;}
</style>
""", unsafe_allow_html=True)

# ---------- Prompts (instructions for the AI) ----------
ANALYSE_PROMPT = """You are a careful research paper analyst.
Read the paper text below and reply with ONLY a JSON object in exactly this shape:
{"title": "", "authors": "", "summary": "2-3 simple sentences",
 "objectives": [""], "methodology": [""], "findings": [""], "limitations": [""]}
Rules:
- Give 3 to 4 points for each list, each point one clear sentence of at most 20 words.
- Use only what the paper says. If something is not stated, write "Not mentioned in the paper".
- Use simple English.
PAPER TEXT:
{paper}"""

ASK_PROMPT = """You are a research assistant. Answer the question using ONLY the paper below.
If the paper does not say, reply exactly: "The paper does not say."
Keep the answer short and in simple English.

PAPER TEXT:
{paper}

CONVERSATION SO FAR:
{history}

QUESTION: {question}"""

SECTIONS = [
    ("objectives", "Objectives", "#2F5BEA", "🎯"),
    ("methodology", "Methodology", "#0B7A75", "🧪"),
    ("findings", "Key Findings", "#1E8E5A", "💡"),
    ("limitations", "Limitations", "#C77A00", "⚠️"),
]

SUGGESTED = ["What problem does it solve?", "What method is used?",
             "What are the main results?", "What are the limitations?"]

# ---------- Helper functions ----------
@st.cache_data(show_spinner=False)
def read_pdf(data):
    reader = PdfReader(io.BytesIO(data))
    text = ""
    for page in reader.pages:
        text += (page.extract_text() or "") + "\n"
    return text, len(reader.pages)


def trim(text):
    """Keep the start of the paper plus a short piece near the conclusion."""
    head = text[:MAX_CHARS]
    low = text.lower()
    for key in ["limitations", "conclusion"]:
        i = low.find(key, MAX_CHARS)
        if i != -1:
            return head + "\n...\n" + text[i:i + 3000]
    return head


def generate(prompt, as_json=False):
    """Send a prompt to Gemini. If a model is busy, try the next one."""
    config = types.GenerateContentConfig(response_mime_type="application/json") if as_json else None
    last_error = None
    for model in MODELS:
        try:
            reply = client.models.generate_content(model=model, contents=prompt, config=config)
            return reply.text
        except Exception as e:
            last_error = e
            time.sleep(1)
    raise last_error


@st.cache_data(show_spinner=False)
def analyse(text):
    return json.loads(generate(ANALYSE_PROMPT.replace("{paper}", text), as_json=True))


def ask(question, history, paper):
    convo = "".join(f"{m['role'].capitalize()}: {m['content']}\n" for m in history[-6:])
    prompt = (ASK_PROMPT.replace("{paper}", trim(paper))
                        .replace("{history}", convo)
                        .replace("{question}", question))
    return generate(prompt)


def build_md(r):
    md = f"# {r.get('title', 'Research paper analysis')}\n\n*{r.get('authors', '')}*\n"
    for key, label, _, _ in SECTIONS:
        md += f"\n## {label}\n" + "".join(f"- {p}\n" for p in r.get(key, []))
    return md + f"\n## Summary\n{r.get('summary', '')}\n"


def build_pdf(r):
    def clean(s):
        return str(s).encode("latin-1", "replace").decode("latin-1")

    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    def write(txt, size, bold=False, gap=2):
        if not txt:
            return
        pdf.set_font("Helvetica", "B" if bold else "", size)
        pdf.multi_cell(0, size * 0.45 + 1.5, clean(txt), new_x="LMARGIN", new_y="NEXT")
        pdf.ln(gap)

    write(r.get("title", "Research paper analysis"), 18, True, 1)
    write(r.get("authors", ""), 10, False, 5)
    for key, label, _, _ in SECTIONS:
        write(label, 14, True, 1)
        for p in r.get(key, []):
            write("- " + str(p), 11, False, 1)
        pdf.ln(3)
    write("Summary", 14, True, 1)
    write(r.get("summary", ""), 11, False, 4)
    write("Generated by Paper Desk. AI can make mistakes; verify important points in the original paper.", 8)
    return bytes(pdf.output())


def stepper(step):
    out = ""
    for i, label in enumerate(["Upload", "Analyse", "Ask"], 1):
        cls = "done" if i < step else "active" if i == step else ""
        out += f'<div class="step {cls}"><span>{i}</span>{label}</div>'
    st.markdown(f'<div class="steps">{out}</div>', unsafe_allow_html=True)

# ---------- Sidebar ----------
with st.sidebar:
    st.markdown("### 📄 Paper Desk")
    st.caption("AI research paper analysis agent")
    st.markdown("**How to use**\n1. Upload a PDF paper\n2. Click **Analyse paper**\n3. Read the report or ask questions")
    st.divider()
    st.caption("AI can make mistakes. Check important points in the original paper.")

# ---------- Header ----------
st.markdown(
    '<div class="header"><h1>📄 Paper Desk</h1>'
    "<p>Upload a research paper, get a clear breakdown in seconds, then ask it questions.</p></div>",
    unsafe_allow_html=True,
)
slot = st.empty()

tab1, tab2, tab3 = st.tabs(["📄 Analyse paper", "💬 Ask the paper", "ℹ️ How it works"])

# ===== Tab 1: Analyse =====
with tab1:
    uploaded = st.file_uploader("Drop a research paper here (PDF)", type="pdf")

    if uploaded:
        text, pages = read_pdf(uploaded.getvalue())
        if len(text.strip()) < 200:
            st.error("No readable text found. This may be a scanned PDF. Try a text-based PDF.")
        else:
            if st.session_state.get("paper_name") != uploaded.name:   # a new paper was chosen
                st.session_state.update(paper_name=uploaded.name, paper_text=text, chat=[])
                st.session_state.pop("report", None)

            words = len(text.split())
            c1, c2, c3 = st.columns(3)
            c1.metric("Pages", pages)
            c2.metric("Words", f"{words:,}")
            c3.metric("Reading time", f"~{max(1, words // 200)} min")
            if len(text) > MAX_CHARS:
                st.caption("For speed, the AI reads the start of the paper plus part of the conclusion.")

            if st.button("✨ Analyse paper", type="primary", use_container_width=True):
                with st.status("Analysing your paper...", expanded=True) as status:
                    try:
                        st.write("📖 Reading the paper")
                        short = trim(text)
                        st.write("🤖 Asking the AI (usually 10 to 30 seconds)")
                        st.session_state["report"] = analyse(short)
                        status.update(label="✅ Report ready", state="complete", expanded=False)
                    except Exception as e:
                        status.update(label="Analysis failed", state="error")
                        st.error(f"The analysis failed: {e}")

    report = st.session_state.get("report")
    if report:
        st.markdown(
            f'<div class="summary"><h2>{html.escape(report.get("title", "Untitled paper"))}</h2>'
            f'<div class="meta">{html.escape(report.get("authors", ""))}</div>'
            f'<div>{html.escape(report.get("summary", ""))}</div></div>',
            unsafe_allow_html=True,
        )
        cols = st.columns(2)
        for i, (key, label, color, icon) in enumerate(SECTIONS):
            points = "".join(f"<li>{html.escape(str(p))}</li>" for p in report.get(key, []))
            with cols[i % 2]:
                st.markdown(
                    f'<div class="card" style="--c:{color}"><h3>{icon} {label}</h3><ul>{points}</ul></div>',
                    unsafe_allow_html=True,
                )

        d1, d2 = st.columns(2)
        d1.download_button("⬇️ Download report (Markdown)", build_md(report),
                           file_name="paper_report.md", mime="text/markdown",
                           use_container_width=True)
        pdf_bytes = None
        if HAS_PDF:
            try:
                pdf_bytes = build_pdf(report)
            except Exception:
                pdf_bytes = None
        if pdf_bytes:
            d2.download_button("⬇️ Download report (PDF)", pdf_bytes,
                               file_name="paper_report.pdf", mime="application/pdf",
                               use_container_width=True)
        else:
            d2.caption("PDF download needs: pip install fpdf2")

# ===== Tab 2: Ask the paper =====
with tab2:
    paper = st.session_state.get("paper_text")
    if not paper:
        st.info("Upload a paper in the first tab, then come back here to ask questions.")
    else:
        st.caption(f"Asking about: {st.session_state.get('paper_name', 'your paper')}")
        for m in st.session_state["chat"]:
            with st.chat_message(m["role"]):
                st.markdown(m["content"])

        st.write("Quick questions:")
        qcols = st.columns(len(SUGGESTED))
        picked = None
        for c, q in zip(qcols, SUGGESTED):
            if c.button(q, use_container_width=True):
                picked = q
        typed = st.chat_input("Ask a question about this paper")
        question = typed or picked

        if question:
            with st.chat_message("user"):
                st.markdown(question)
            with st.chat_message("assistant"):
                with st.spinner("Thinking..."):
                    try:
                        answer = ask(question, st.session_state["chat"], paper)
                    except Exception as e:
                        answer = f"Sorry, the answer failed: {e}"
                st.markdown(answer)
            st.session_state["chat"] += [
                {"role": "user", "content": question},
                {"role": "assistant", "content": answer},
            ]

# ===== Tab 3: How it works =====
with tab3:
    st.markdown("""
### How Paper Desk works
1. **Upload:** you choose a PDF research paper.
2. **Read:** the app extracts the text from the PDF.
3. **Prompt:** the text is sent to Gemini with a structured prompt (role, task, rules, output format).
4. **Analyse:** the AI returns objectives, methodology, findings, limitations and a summary.
5. **Ask:** you can ask follow-up questions, and the AI answers only from the paper.
6. **Fast and reliable:** the app sends only the important part of the paper, remembers results, and falls back to another model if one is busy.

**Note:** AI can make mistakes. Always check important points against the original paper.
""")

# ---------- Step tracker (filled last, so it shows the current state) ----------
current = 3 if st.session_state.get("report") else 2 if st.session_state.get("paper_text") else 1
with slot:
    stepper(current)