"""Lesson 10: a tool-calling agent with ToolNode and a conditional edge.

The graph has two nodes: "agent" (the LLM with tools bound) and "action" (a prebuilt
ToolNode). A conditional edge routes to "action" when the model requests a tool call
and to END otherwise. "action" loops back to "agent", forming the agent loop.

Demos: Tavily web search, a custom date tool, a question that needs no tool, and a
custom math tool (practice solutions).

Install with: pip install -r 04-LANGGRAPH/requirements.txt (separate venv from Modules 01-03)
Requires OPENAI_API_KEY and TAVILY_API_KEY in .env.

Run from the repo root:
    python 04-LANGGRAPH/10-TOOL-CALLING-AGENT/tool_calling_agent.py
"""

import operator
import os
from datetime import date
from typing import Annotated, Literal, Sequence, TypedDict

from dotenv import load_dotenv
from langchain.tools import tool
from langchain_community.tools.tavily_search import TavilySearchResults
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langchain_openai import ChatOpenAI
from langgraph.graph import StateGraph, END
from langgraph.prebuilt import ToolNode

load_dotenv()
openai_api_key = os.environ["OPENAI_API_KEY"]  # fails fast if the key is missing
tavily_api_key = os.environ["TAVILY_API_KEY"]  # TavilySearchResults reads it from the environment

# --- Model and state -------------------------------------------------------------------

llm = ChatOpenAI(model = "gpt-4.1-mini", temperature = 0, streaming = True)  # listed for shutdown on 14 Jan 2027; replacement: gpt-6-luna


class AgentState(TypedDict):
    # "messages" holds the conversation. operator.add is the reducer: LangGraph appends
    # each node's returned messages to the list instead of replacing it.
    messages: Annotated[Sequence[BaseMessage], operator.add]


# --- Tools -----------------------------------------------------------------------------

# Deprecated in favour of langchain-tavily's TavilySearch, but kept as in the course (pinned version).
tavily_search_tool = TavilySearchResults(max_results = 3)
tools_list_single = [tavily_search_tool]


@tool
def get_current_date_tool():
    """Returns the current date in 'YYYY-MM-DD' format. Useful for finding flights/hotels relative to today."""
    return date.today().isoformat()


@tool
def simple_math_tool(operand1: float, operand2: float, operation: Literal["add", "subtract"]):
    """
    Performs simple addition or subtraction on two numbers.
    Specify 'add' or 'subtract' for the operation.
    """
    print(f"DEBUG: Executing Math Tool: {operand1} {operation} {operand2}")
    if operation == "add":
        result = operand1 + operand2
        return f"The result of {operand1} + {operand2} is {result}"
    elif operation == "subtract":
        result = operand1 - operand2
        return f"The result of {operand1} - {operand2} is {result}"
    else:
        return "Invalid operation specified. Use 'add' or 'subtract'."


# --- Graph -----------------------------------------------------------------------------

def make_call_model_with_tools(tools: list):
    """Outer function captures the tools; the inner function is the graph node."""
    def call_model_with_tools(state: AgentState):
        print("DEBUG: Entering call_model_with_tools node")
        messages = state["messages"]
        model_with_tools = llm.bind_tools(tools)  # Binds the tools to the language model
        response = model_with_tools.invoke(messages)  # Feeds the conversation history into the model
        return {"messages": [response]}  # Return the model response as a new message

    return call_model_with_tools


def should_continue(state: AgentState) -> Literal["action", "__end__"]:
    """Determines the next step: continue with tools or end."""
    print("DEBUG: Entering should_continue node")
    last_message = state["messages"][-1]
    if isinstance(last_message, AIMessage) and hasattr(last_message, "tool_calls") and last_message.tool_calls:
        print("DEBUG: Decision: continue (route to action)")
        return "action"
    else:
        print("DEBUG: Decision: end (route to END)")
        return END


def build_graph_one_tool(tools_list):
    tool_node = ToolNode(tools_list)  # prebuilt node that runs the requested tool calls
    call_node_fn = make_call_model_with_tools(tools_list)

    graph_one_tool = StateGraph(AgentState)
    graph_one_tool.add_node("agent", call_node_fn)
    graph_one_tool.add_node("action", tool_node)
    graph_one_tool.set_entry_point("agent")
    graph_one_tool.add_conditional_edges(
        "agent",  # Source node name
        should_continue,  # Function to decide the route
        {"action": "action", END: END},  # Mapping: {"decision": "destination_node_name"}
    )
    graph_one_tool.add_edge("action", "agent")  # loop back after running tools
    app = graph_one_tool.compile()

    # The notebook renders a PNG with draw_mermaid_png(), which calls the mermaid.ink web
    # service by default. The script prints the Mermaid text instead.
    print(app.get_graph().draw_mermaid())
    return app


def app_call(app, messages):
    final_state = app.invoke({"messages": [HumanMessage(content=messages)]})
    for i in final_state["messages"]:
        print(f"--- {i.type} ---")
        print(i.content)
        if i.additional_kwargs != {}:
            print(i.additional_kwargs)
    return final_state["messages"][-1].content, final_state


def print_output(output, history):
    print("\n==================== OUTPUT ====================")
    print(output)
    print("\n==================== HISTORY ===================")
    print(history)


def main():
    print("=== Web search with one tool ===")
    app = build_graph_one_tool(tools_list_single)
    output, history = app_call(app, "What's the latest news on France in May 2025? Is it a good time to visit?")
    print_output(output, history)

    print("\n=== Custom tool: current date ===")
    app_current_date = build_graph_one_tool([get_current_date_tool])
    output, history = app_call(app_current_date, "What is the current date?")

    print("\n=== Practice solution: a question that needs no tool ===")
    # Expected: should_continue decides "end" and the action node never runs.
    output, history = app_call(app, "What is 2 + 2?")
    print_output(output, history)

    print("\n=== Practice solution: custom math tool ===")
    app_po = build_graph_one_tool([simple_math_tool])
    for query in ("What is 123.5 + 456.7?", "Calculate 100 minus 33.3"):
        print(f"\nTesting Math Tool (Query: '{query}')...")
        output, _ = app_call(app_po, query)
        print("\n--- Final Output ---")
        print(output)


if __name__ == "__main__":
    main()
