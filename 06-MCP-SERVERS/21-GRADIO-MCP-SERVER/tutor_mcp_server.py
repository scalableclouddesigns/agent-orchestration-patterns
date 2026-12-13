"""Lesson 21: an MCP server built with Gradio (the AI Tutor toolkit).

Four Python functions become MCP tools when the Gradio app launches with mcp_server=True:
  explain_concept, summarize_text, generate_flashcards, quiz_me
Each tool calls OpenAI and streams partial text. Gradio builds each tool's JSON schema from the
function's type hints and docstring, and serves:
  - a web UI                     http://127.0.0.1:7860/
  - MCP over Streamable HTTP     http://127.0.0.1:7860/gradio_api/mcp/
  - MCP over HTTP+SSE (legacy)   http://127.0.0.1:7860/gradio_api/mcp/sse   <- used by the course client
  - a plain JSON tool schema     http://127.0.0.1:7860/gradio_api/mcp/schema

The server has no authentication and every tool call spends your OpenAI credits, so it binds to
127.0.0.1 (the course used 0.0.0.0, which exposes it to your whole network).

Install with: pip install -r requirements.txt (the root environment, shared with Modules 01-02)
Requires OPENAI_API_KEY in .env.

Run from the repo root, and leave it running for lesson 22:
    python 06-MCP-SERVERS/21-GRADIO-MCP-SERVER/tutor_mcp_server.py              # course server
    python 06-MCP-SERVERS/21-GRADIO-MCP-SERVER/tutor_mcp_server.py --practice   # + practice solutions
Inspect it with MCP Inspector (Node.js): see the module README.
"""

import os
import sys
from typing import Generator

import gradio as gr
from dotenv import load_dotenv
from openai import OpenAI

# --- Environment and OpenAI client -------------------------------------------------------
load_dotenv()
openai_api_key = os.getenv("OPENAI_API_KEY")
if not openai_api_key:
    raise ValueError("OPENAI_API_KEY not found in .env file. Server cannot start.")

client = OpenAI(api_key=openai_api_key)
MODEL_NAME = "gpt-6-luna"  # course: gpt-4o-mini (shuts down 14 Jan 2027; gpt-6-luna is the listed replacement)

PRACTICE = "--practice" in sys.argv

# Mapping from integers (1-5) to explanation levels
EXPLANATION_LEVELS = {
    1: "like I'm 5 years old",
    2: "like I'm 10 years old",
    3: "like a high school student",
    4: "like a college student",
    5: "like an expert in the field",
}


def _stream(messages, temperature):
    """Call OpenAI with streaming and yield the growing text, so Gradio can stream it."""
    stream = client.chat.completions.create(
        model=MODEL_NAME,
        messages=messages,
        stream=True,
        temperature=temperature,
    )
    partial = ""
    for chunk in stream:
        delta = getattr(chunk.choices[0].delta, "content", None)
        if delta:
            partial += delta
            yield partial


# --- MCP tools: the docstring and type hints become each tool's description and schema ----
def explain_concept(question: str, level: int) -> Generator[str, None, None]:
    """Stream an explanation of *question* at the requested *level* (1‑5)."""
    if not question.strip():
        yield "Error: question cannot be blank."
        return

    level_desc = EXPLANATION_LEVELS.get(level, "clearly and concisely")
    system_prompt = "You are a helpful AI Tutor. Explain the following concept " f"{level_desc}."
    yield from _stream(
        [{"role": "system", "content": system_prompt}, {"role": "user", "content": question}],
        temperature=0.7,
    )


def summarize_text(text: str, compression_ratio: float = 0.3) -> Generator[str, None, None]:
    """Stream a summary of *text* compressed to roughly *compression_ratio* length.

    *compression_ratio* should be between 0.1 and 0.8.
    """
    if not text.strip():
        yield "Error: text cannot be blank."
        return
    ratio = max(0.1, min(compression_ratio, 0.8))
    system_prompt = (
        "You are a world‑class summarizer. Reduce the following text to about "
        f"{int(ratio*100)}% of its original length while preserving key ideas."
    )
    yield from _stream(
        [{"role": "system", "content": system_prompt}, {"role": "user", "content": text}],
        temperature=0.5,
    )


def generate_flashcards(topic: str, num_cards: int = 5) -> Generator[str, None, None]:
    """Stream *num_cards* Q/A flashcards for *topic* in JSON lines format."""
    if num_cards < 1 or num_cards > 20:
        yield "Error: num_cards must be between 1 and 20."
        return
    if not topic.strip():
        yield "Error: topic cannot be blank."
        return

    system_prompt = (
        "You are an AI that generates study flashcards. "
        'Return each flashcard on its own line as JSON: {"q": <question>, "a": <answer>}'
    )
    user_prompt = f"Create {num_cards} flashcards about {topic}."
    yield from _stream(
        [{"role": "system", "content": system_prompt}, {"role": "user", "content": user_prompt}],
        temperature=0.8,
    )


def quiz_me(topic: str, level: int = 3, num_questions: int = 5) -> Generator[str, None, None]:
    """Stream a quiz with numbered Qs then reveal answers after all questions."""
    if num_questions < 1 or num_questions > 15:
        yield "Error: num_questions must be between 1 and 15."
        return
    if not topic.strip():
        yield "Error: topic cannot be blank."
        return

    level_desc = EXPLANATION_LEVELS.get(level, "at an intermediate level")
    system_prompt = (
        "You are an AI quiz master. Generate a quiz of multiple‑choice questions "
        f"about {topic} {level_desc}. Number the questions. After listing all Qs, "
        "add an \nANSWER KEY section with the correct options."
    )
    yield from _stream([{"role": "system", "content": system_prompt}], temperature=0.7)


# --- Practice solutions (enabled with --practice) ----------------------------------------
# 1. A more descriptive docstring: the LLM only sees this text, so it is the tool's contract.
IMPROVED_EXPLAIN_DOC = (
    "Stream an explanation of *question* at the requested *level* (1‑5). If 1, explanation would be "
    "like we are talking to a 5 year old and if 5, explanation would be technical and complex."
)


# 2. A fifth tool: explain a concept in a chosen language
def explain_concept_in_language(question: str, level: int, language: str) -> Generator[str, None, None]:
    """Stream an explanation of *question* at the requested *level* (1‑5) in the specified *language*.
    Need: question, level, language"""
    if not question.strip():
        yield "Error: question cannot be blank."
        return

    level_desc = EXPLANATION_LEVELS.get(level, "clearly and concisely")
    system_prompt = (
        "You are a helpful AI Tutor. Explain the following concept "
        f"{level_desc} in the following language: {language}"
    )
    yield from _stream(
        [{"role": "system", "content": system_prompt}, {"role": "user", "content": question}],
        temperature=0.7,
    )


# --- Gradio app: each .click() handler is also registered as an MCP tool ------------------
def build_demo(practice: bool = False) -> gr.Blocks:
    if practice:
        explain_concept.__doc__ = IMPROVED_EXPLAIN_DOC

    with gr.Blocks() as demo:
        gr.Markdown("# AI Tutor MCP Toolkit – Demo Console")
        with gr.Tab("Explain Concept"):
            q = gr.Textbox(label="Concept / Question")
            lvl = gr.Slider(1, 5, value=3, step=1, label="Explanation Level")
            out1 = gr.Markdown()
            gr.Button("Explain").click(explain_concept, inputs=[q, lvl], outputs=out1)
        if practice:
            with gr.Tab("Explain Concept in Language"):
                q_lang = gr.Textbox(label="Concept / Question")
                lvl_lang = gr.Slider(1, 5, value=3, step=1, label="Explanation Level")
                lang = gr.Textbox(label="Language")
                out_lang = gr.Markdown()
                gr.Button("Explain").click(
                    explain_concept_in_language, inputs=[q_lang, lvl_lang, lang], outputs=out_lang
                )
        with gr.Tab("Summarize Text"):
            txt = gr.Textbox(lines=8, label="Long Text")
            ratio = gr.Slider(0.1, 0.8, value=0.3, step=0.05, label="Compression Ratio")
            out2 = gr.Markdown()
            gr.Button("Summarize").click(summarize_text, inputs=[txt, ratio], outputs=out2)
        with gr.Tab("Flashcards"):
            topic_fc = gr.Textbox(label="Topic")
            n_fc = gr.Slider(1, 20, value=5, step=1, label="# Cards")
            out3 = gr.Markdown()
            gr.Button("Generate").click(generate_flashcards, inputs=[topic_fc, n_fc], outputs=out3)
        with gr.Tab("Quiz Me"):
            topic_q = gr.Textbox(label="Topic")
            lvl_q = gr.Slider(1, 5, value=3, step=1, label="Difficulty Level")
            n_q = gr.Slider(1, 15, value=5, step=1, label="# Questions")
            out4 = gr.Markdown()
            gr.Button("Start Quiz").click(quiz_me, inputs=[topic_q, lvl_q, n_q], outputs=out4)
    return demo


if __name__ == "__main__":
    print("Starting AI Tutor MCP Toolkit on port 7860…" + (" (with practice solutions)" if PRACTICE else ""))
    # mcp_server=True turns the app's event handlers into MCP tools.
    # Course: server_name="0.0.0.0". Use that only behind authentication on a trusted network.
    build_demo(PRACTICE).launch(server_name="127.0.0.1", mcp_server=True)
