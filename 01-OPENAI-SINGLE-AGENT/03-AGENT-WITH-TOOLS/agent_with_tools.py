"""Step 3: an agent that calls tools.

Registers a Tavily web-search function as a tool for a "Live Market Researcher"
agent, then builds an "Analyst Agent" that combines that tool with OpenAI's
hosted Code Interpreter. Both keep conversation memory through an SQLiteSession.

Requires OPENAI_API_KEY and TAVILY_API_KEY in .env.

Run from the repo root:
    python 01-OPENAI-SINGLE-AGENT/03-AGENT-WITH-TOOLS/agent_with_tools.py
"""

import asyncio
import os

import requests
from dotenv import load_dotenv
from typing_extensions import TypedDict
from agents import Agent, CodeInterpreterTool, Runner, SQLiteSession, function_tool

load_dotenv()
tavily_api_key = os.getenv("TAVILY_API_KEY")


# --- Tool 1: custom function tool (Tavily web search) ---------------------------

class TavilySearchParams(TypedDict):
    """Parameters the model must supply when it calls the tool."""
    query: str         # The search query string
    max_results: int   # The maximum number of results to return


@function_tool
def tavily_search(params: TavilySearchParams) -> str:
    """
    Calls the Tavily API and returns a string summary of top search results.

    Args:
        params (TavilySearchParams): Dictionary with 'query' (str) and 'max_results' (int).

    Returns:
        str: A formatted string summarizing the top search results, or an error message.
    """
    url = "https://api.tavily.com/search"
    headers = {"Content-Type": "application/json"}
    payload = {
        "api_key": tavily_api_key,
        "query": params["query"],
        "max_results": params.get("max_results", 2),  # default to 2 results
    }

    response = requests.post(url, json=payload, headers=headers)

    if response.status_code == 200:
        results = response.json().get("results", [])
        summary = "\n".join([f"{i+1}. {r['title']}: {r['content']}" for i, r in enumerate(results)])
        return summary if summary else "No relevant results found."
    else:
        return f"Tavily API error: {response.status_code}"


# --- Tool 2: hosted tool (runs Python in an OpenAI-managed sandbox) -------------

code_interpreter = CodeInterpreterTool(
    tool_config={"type": "code_interpreter", "container": {"type": "auto"}}
)


# --- Agents ---------------------------------------------------------------------

live_researcher_agent = Agent(
    name="Live Market Researcher",
    instructions="""
CONTEXT:
You are a world-class market research assistant with access to real-time web search via the tavily_search tool.

INSTRUCTION:
- Analyze the user's question and determine if recent or real-time information is needed.
- If the question involves recent events, news, or product info, always call tavily_search.
- Summarize search results clearly and concisely, do not copy-paste.
- Always start your answer with: "🔍 According to a web search …"

INPUT:
You will receive a conversation history and the latest user question. Use the full context to inform your response.

OUTPUT:
Provide a clear, well-structured answer that references the search results when appropriate. If you use tavily_search, integrate the findings into your summary.
""",
    model="gpt-4.1-mini",
    tools=[tavily_search],
)

analyst_agent = Agent(
    name="Analyst Agent",
    instructions="""
CONTEXT:
You are a world-class market research assistant with access to both real-time web search (via the tavily_search tool) and Python code execution (via the code_interpreter tool).

INSTRUCTION:
- Carefully analyze the user's question to determine whether it requires:
    - Recent or real-time information (use tavily_search),
    - Data analysis, calculations, or code execution (use code_interpreter),
    - Or a combination of both tools.
- Use tavily_search for up-to-date facts, news, or product information.
- Use code_interpreter for tasks involving data analysis, calculations, or code-based reasoning.
- If the task benefits from both tools, use them together and integrate the results.
- Clearly summarize your findings and reasoning. Do not copy-paste search results; always paraphrase.
- When using search, begin your answer with: "🔍 According to a web search …"
- When using code, explain your process and results clearly.

INPUT:
You will receive a conversation history and the latest user question. Use the full context to decide which tool(s) to use and to inform your response.

OUTPUT:
Provide a clear, well-structured answer. Reference search results and/or code outputs as appropriate, and integrate them into your summary.
""",
    model="gpt-4.1-mini",
    tools=[tavily_search, code_interpreter],
)


async def main() -> None:
    if not tavily_api_key:
        raise SystemExit("TAVILY_API_KEY is not set. Add it to .env (see .env.example).")

    # 1. Live researcher: the model decides to call tavily_search for recent information
    session = SQLiteSession("live_researcher_practice")

    q1 = "What do reviewers say about the new Tesla Cybertruck?"
    print(f"User: {q1}")
    run1 = await Runner.run(live_researcher_agent, q1, session=session)
    print(f"🤖 Agent's Answer:\n{run1.final_output}\n")

    # Follow-up uses the session history from the previous run
    q2 = "Summarize the main features in one paragraph"
    print(f"User: {q2}")
    run2 = await Runner.run(live_researcher_agent, q2, session=session)
    print(f"🤖 Agent's Answer:\n{run2.final_output}\n")

    # 2. Analyst: combines web search with Python execution
    analyst_session = SQLiteSession("live_researcher")
    q3 = (
        "Find the current price of a Tesla Cyber Truck in Canada. "
        "Then, simulate how the price would change if import tariffs increased from 5% to 20% in 1% increments. "
        "For each tariff rate, calculate the new price using Python and provide a summary of the results across all scenarios."
    )
    print(f"User: {q3}")
    run3 = await Runner.run(starting_agent=analyst_agent, input=q3, session=analyst_session)
    print(f"🤖 Agent's Answer:\n{run3.final_output}")


if __name__ == "__main__":
    asyncio.run(main())
