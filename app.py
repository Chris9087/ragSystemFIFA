"""Milestone 5 — Generation + Gradio Interface.

Wires retrieval (retrieve.py) → Groq LLM → Gradio UI.
Grounding is enforced in the system prompt; source attribution is programmatic
(always appended from chunk metadata, never left to the LLM).

Run:  python app.py
"""

import os
from dotenv import load_dotenv

load_dotenv()  # reads GEMINI_API_KEY from .env

from groq import Groq
import gradio as gr
from retrieve import retrieve

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

MODEL = "llama-3.3-70b-versatile"

SYSTEM_PROMPT = """You are a World Cup 2026 matchday assistant for MetLife Stadium in the New York/New Jersey area.

Answer using ONLY the information in the numbered documents provided below.
Do NOT use any knowledge from outside these documents.
If the documents do not contain enough information to answer the question, respond with exactly:
"I don't have enough information on that in my current sources."

Always cite the source number(s) [1], [2], etc. inline when you use information from them."""

_client = None


def _get_client():
    global _client
    if _client is None:
        api_key = os.environ.get("GROQ_API_KEY")
        if not api_key:
            raise ValueError("GROQ_API_KEY not found. Copy env.example to .env and add your key.")
        _client = Groq(api_key=api_key)
    return _client


# ---------------------------------------------------------------------------
# Core pipeline
# ---------------------------------------------------------------------------

def build_context(chunks: list) -> str:
    lines = []
    for i, chunk in enumerate(chunks, 1):
        lines.append(f"[{i}] Source: {chunk['source_name']}")
        lines.append(f"    {chunk['text']}")
        lines.append("")
    return "\n".join(lines)


def generate(query: str, context: str) -> str:
    user_message = f"Documents:\n{context}\n\nQuestion: {query}"
    try:
        response = _get_client().chat.completions.create(
            model=MODEL,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user",   "content": user_message},
            ],
            temperature=0.1,
            max_tokens=512,
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        if "429" in str(e) or "rate_limit" in str(e).lower():
            return "Rate limit reached — please wait a moment and try again."
        raise


def build_sources(chunks: list) -> str:
    seen = set()
    lines = []
    for chunk in chunks:
        key = chunk["source_name"]
        if key not in seen:
            seen.add(key)
            lines.append(f"• {chunk['source_name']}\n  {chunk['source_url']}")
    return "\n\n".join(lines)


def answer(query: str):
    query = query.strip()
    if not query:
        return "", ""

    chunks = retrieve(query, k=5)
    context = build_context(chunks)
    llm_answer = generate(query, context)
    sources = build_sources(chunks)
    return llm_answer, sources


# ---------------------------------------------------------------------------
# Gradio UI
# ---------------------------------------------------------------------------

EXAMPLES = [
    "What do I need to take the NJ TRANSIT train to the stadium?",
    "Where can I eat for $26 in NYC during the World Cup?",
    "What time do MetLife parking lots open on matchday?",
    "How do I get from Manhattan to MetLife Stadium?",
    "What items are banned from MetLife Stadium?",
]

# World Cup USA 2026 theme: navy, red, white
CSS = """
body, .gradio-container {
    background-color: #0a1628 !important;
    color: #ffffff !important;
    font-family: 'Arial', sans-serif;
}
h1, h2, h3, p, label {
    color: #ffffff !important;
}
.gr-button-primary {
    background-color: #bf0a30 !important;
    border-color: #bf0a30 !important;
    color: #ffffff !important;
    font-weight: bold;
}
.gr-button-primary:hover {
    background-color: #8b0020 !important;
}
.gr-textbox textarea, .gr-textbox input {
    background-color: #1a2a4a !important;
    color: #ffffff !important;
    border-color: #bf0a30 !important;
}
.gr-panel, .gr-box {
    background-color: #0f1f3d !important;
    border-color: #bf0a30 !important;
}
.gr-examples {
    background-color: #0f1f3d !important;
}
footer { display: none !important; }
"""

with gr.Blocks(title="World Cup 2026 Matchday Guide", css=CSS) as demo:
    gr.Markdown(
        """
        # 🏆 World Cup 2026 Matchday Guide
        ### MetLife Stadium — New York / New Jersey
        Ask anything about getting to the stadium, parking, transit, dining, or stadium policies.
        *Answers are grounded in official sources only.*
        """
    )

    with gr.Row():
        with gr.Column(scale=3):
            question = gr.Textbox(
                label="Your question",
                placeholder="e.g. What do I need to ride NJ TRANSIT to the stadium?",
                lines=2,
            )
            ask_btn = gr.Button("⚽ Ask", variant="primary")

    with gr.Row():
        with gr.Column(scale=2):
            answer_box = gr.Textbox(
                label="Answer",
                lines=8,
                interactive=False,
            )
        with gr.Column(scale=1):
            sources_box = gr.Textbox(
                label="Sources consulted",
                lines=8,
                interactive=False,
            )

    gr.Examples(
        examples=EXAMPLES,
        inputs=question,
        label="Example questions",
    )

    ask_btn.click(fn=answer, inputs=question, outputs=[answer_box, sources_box])
    question.submit(fn=answer, inputs=question, outputs=[answer_box, sources_box])


if __name__ == "__main__":
    demo.launch()
