"""Lesson 09: a linear LangGraph workflow with no tools.

Builds three StateGraphs over a TypedDict state:
  1. summarize                              (one node)
  2. summarize -> translate                 (two nodes, English to Spanish)
  3. summarize -> translate -> sentiment    (practice solution)
Each node is a plain function that calls the LLM and returns an updated state.

Install with: pip install -r 04-LANGGRAPH/requirements.txt (separate venv from Modules 01-03)
Requires OPENAI_API_KEY in .env.

Run from the repo root:
    python 04-LANGGRAPH/09-LINEAR-WORKFLOW/linear_workflow.py
"""

import os
from typing import TypedDict

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langgraph.graph import StateGraph, END

load_dotenv()
openai_api_key = os.environ["OPENAI_API_KEY"]  # fails fast if the key is missing

# --- 1. Summarization workflow ---------------------------------------------------------

# State is how information persists and flows between nodes.
# Each node receives the current state and returns an updated state.
class AgentState(TypedDict):
    input_text: str
    summary: str


def summarize_step(state: AgentState) -> AgentState:
    """Create a concise summary of the input text."""
    llm = ChatOpenAI(model = "gpt-5.6-terra")  # course used gpt-3.5-turbo (shut down 23 Oct 2026)
    prompt = f"Please summarize the following text in one sentence that captures the main points: {state['input_text']}"
    result = llm.invoke([prompt])
    return {
        "input_text": state["input_text"],  # Keep the original text
        "summary": result.content  # Add the summary
    }


def build_summarize_graph():
    workflow = StateGraph(AgentState)
    workflow.add_node("summarize", summarize_step)
    workflow.add_edge("summarize", END)
    workflow.set_entry_point("summarize")
    return workflow


sample_text = """
    Electric cars work by using electricity stored in a battery pack to power an electric motor, which drives the wheels.
    Unlike gasoline-powered vehicles that rely on internal combustion engines, electric vehicles (EVS) use electric motors that are more efficient and produce zero emissions during operation.
    When you press the accelerator, the battery sends power to the motor, which instantly provides torque to move the car.
    The battery is recharged by plugging the car into an external power source, such as a home charger or public charging station.
    Some electric cars also feature regenerative braking, which captures energy during braking and feeds it back into the battery to improve efficiency.
    """

# --- 2. Summarization + translation workflow -------------------------------------------

class TranslateState(TypedDict):
    input_text: str
    summary: str
    translated_summary: str


def translate_step(state: TranslateState) -> TranslateState:
    """Translate text"""
    llm = ChatOpenAI(model = "gpt-4o-mini")  # listed for shutdown on 14 Jan 2027; replacement: gpt-6-luna
    prompt = f"Please translate from english to spanish: {state['summary']}"
    result = llm.invoke([prompt])
    return {
        "input_text": state["input_text"],  # Keep the original text
        "summary": state["summary"],
        "translated_summary": result.content
    }


def build_translate_graph():
    workflow = StateGraph(TranslateState)
    workflow.add_node("summarize", summarize_step)
    workflow.add_edge("summarize", "translate")
    workflow.add_node("translate", translate_step)
    workflow.set_entry_point("summarize")
    # As in the course, "translate" has no edge to END; LangGraph finishes when no node is left to run.
    return workflow


sample_text_2 = """
    Electric cars are awesome! I love them so much! They work by using electricity stored in a battery pack to power an electric motor, which drives the wheels.
    Unlike gasoline-powered vehicles that rely on internal combustion engines, electric vehicles (EVS) use electric motors that are more efficient and produce zero emissions during operation.
    When you press the accelerator, the battery sends power to the motor, which instantly provides torque to move the car.
    The battery is recharged by plugging the car into an external power source, such as a home charger or public charging station.
    Some electric cars also feature regenerative braking, which captures energy during braking and feeds it back into the battery to improve efficiency.
    """

practice_text = """The internet is a global network that connects millions of computers and devices, allowing people to share information, communicate, and access services from anywhere in the world.
It works by transmitting data through a complex system of servers, cables, and wireless signals.
The internet has transformed how we live, work, and learn—making it easy to search for knowledge, shop online,
stream videos, use social media, and stay in touch with others. It continues to evolve, shaping nearly every aspect of modern life."""

# --- 3. Practice solution: add a sentiment node ----------------------------------------

class SentimentState(TypedDict):
    input_text: str
    summary: str
    translated_summary: str
    sentiment: str


def summarize_step_v2(state: SentimentState) -> SentimentState:
    llm = ChatOpenAI(model="gpt-4o-mini")  # listed for shutdown on 14 Jan 2027; replacement: gpt-6-luna
    prompt = f"Summarize this text:\n\n{state['input_text']}"
    result = llm.invoke([prompt])
    # **state copies every existing key, then "summary" is overwritten
    return {**state, "summary": result.content}


def translate_step_v2(state: SentimentState) -> SentimentState:
    llm = ChatOpenAI(model="gpt-4o-mini")  # listed for shutdown on 14 Jan 2027; replacement: gpt-6-luna
    prompt = f"Please translate from English to Spanish: {state['summary']}"
    result = llm.invoke([prompt])
    return {**state, "translated_summary": result.content}


def sentiment_step(state: SentimentState) -> SentimentState:
    llm = ChatOpenAI(model="gpt-4o-mini")  # listed for shutdown on 14 Jan 2027; replacement: gpt-6-luna
    # Course note: the task asks to classify the translated text, but the solution classifies input_text.
    prompt = f"Classify the sentiment of the following text as positive, negative, or neutral:\n\n{state['input_text']}"
    result = llm.invoke([prompt])
    return {**state, "sentiment": result.content.strip()}


def build_sentiment_graph():
    workflow = StateGraph(SentimentState)
    workflow.add_node("summarize", summarize_step_v2)
    workflow.add_node("translate", translate_step_v2)
    workflow.add_node("analyze_sentiment", sentiment_step)
    workflow.add_edge("summarize", "translate")
    workflow.add_edge("translate", "analyze_sentiment")
    workflow.set_entry_point("summarize")
    return workflow


def main():
    print("=== 1. Summarize ===")
    graph = build_summarize_graph().compile()
    print(graph.get_graph().draw_mermaid())
    result = graph.invoke({"input_text": sample_text, "summary": ""})
    print(result["summary"])

    print("\n=== 2. Summarize + translate ===")
    graph = build_translate_graph().compile()
    print(graph.get_graph().draw_mermaid())
    result = graph.invoke({"input_text": sample_text_2, "summary": "", "translated_summary": ""})
    print("=== Generated Summary ===")
    print(result["summary"])
    print("\n=== Translated Summary ===")
    print(result["translated_summary"])

    print("\n=== Practice solution: summarize a different text ===")
    # As in the course notebook, this reuses the summarize + translate graph and prints the summary.
    result = graph.invoke({"input_text": practice_text, "summary": ""})
    print(result["summary"])

    print("\n=== Practice solution: summarize + translate + sentiment ===")
    graph = build_sentiment_graph().compile()
    print(graph.get_graph().draw_mermaid())
    result = graph.invoke({"input_text": sample_text.strip(), "summary": "", "translated_summary": "", "sentiment": ""})
    print("=== Generated Summary ===")
    print(result["summary"])
    print("\n=== Translated Summary ===")
    print(result["translated_summary"])
    print("\n=== Sentiment ===")
    print(result["sentiment"])


if __name__ == "__main__":
    main()
