"""Lesson 22: an OpenAI Agents SDK agent that uses the lesson 21 MCP server's tools.

The agent has no tools of its own. It connects to the MCP server, discovers the tools at run
time (tools/list) and calls them over the protocol (tools/call). Compare Modules 01-02, where
every tool was a Python function decorated with @function_tool inside the agent's process.

Demos, in order:
  1. Fetch Gradio's plain JSON tool schema over HTTP (what the course calls the manifest)
  2. Discover the same tools through the MCP protocol with list_tools()
  3. A scripted two-turn conversation, carrying history with result.to_input_list(),
     then print which MCP tools the agent called
  4. Practice: the same two turns without history (the second turn loses the topic)
Optional:
  --chat              interactive chat loop instead of demos 3-4 (type exit or quit to stop)
  --streamable-http   connect over Streamable HTTP instead of the course's HTTP+SSE

Start the lesson 21 server first, in another terminal.
Install with: pip install -r requirements.txt (the root environment, shared with Modules 01-02)
Requires OPENAI_API_KEY in .env.

Run from the repo root:
    python 06-MCP-SERVERS/22-MCP-AGENT-CLIENT/mcp_agent_client.py
    python 06-MCP-SERVERS/22-MCP-AGENT-CLIENT/mcp_agent_client.py --chat
    python 06-MCP-SERVERS/22-MCP-AGENT-CLIENT/mcp_agent_client.py --streamable-http
"""

import asyncio
import json
import os
import sys

import httpx
from agents import Agent, Runner
from agents.mcp import MCPServerSse, MCPServerStreamableHttp
from dotenv import load_dotenv

load_dotenv()
os.environ["OPENAI_API_KEY"]  # fails fast if the key is missing

# Where the lesson 21 server listens. Gradio serves both transports on the same app.
MCP_BASE = "http://localhost:7860/gradio_api/mcp/sse"  # HTTP+SSE, as in the course
MCP_STREAMABLE_HTTP = "http://localhost:7860/gradio_api/mcp/"  # Streamable HTTP, the current MCP transport

MODEL = "gpt-6-luna"  # course: gpt-4o-mini (shuts down 14 Jan 2027; gpt-6-luna is the listed replacement)

INSTRUCTIONS = """
    Context
    -------
    You are an AI assistant with access to an MCP server exposing **four streaming tools**:

    1. **explain_concept**
    Arguments: { "question": <str>, "level": <int 1‑5> }
    • Streams an explanation of any concept at the requested depth.

    2. **summarize_text**
    Arguments: { "text": <str>, "compression_ratio": <float 0.1‑0.8> }
    • Streams a concise summary ~compression_ratio × original length.

    3. **generate_flashcards**
    Arguments: { "topic": <str>, "num_cards": <int 1‑20> }
    • Streams JSON‑lines flashcards: one card per line `{ "q":…, "a":… }`.

    4. **quiz_me**
    Arguments: { "topic": <str>, "level": <int 1‑5>, "num_questions": <int 1‑15> }
    • Streams an MC‑question quiz, then an ANSWER KEY section.

    Objective
    ---------
    Help users learn by:
    • Explaining concepts at the depth they request.
    • Summarising long passages.
    • Generating flashcards for self‑study.
    • Quizzing them interactively.

    How to respond
    --------------
    • For each user request, decide which tool (if any) fulfils it best.
    • Call the tool via MCP by returning *only* the JSON with `"tool"` and `"arguments"` (no extra text).
    • If a follow‑up conversation is needed (e.g., clarification), ask the user first.
    • If no tool fits, answer directly in plain language.

    Examples
    --------
    User: “Explain quantum tunnelling like I’m 10.”
    → Call `explain_concept` with { "question": "quantum tunnelling", "level": 2 }

    User: “Summarise this article to 20 %.” + <article text>
    → Call `summarize_text` with { "text": "...", "compression_ratio": 0.2 }

    Chat capability
    ---------------
    After each tool call completes (streaming back to the user), remain in the chat loop ready for the next user turn.
    """

# The two prompts from the instructor's recorded run
DEMO_PROMPTS = [
    "explain how iphone works in a simple term",
    "generate a list of 10 questions as part of a quiz",
]


def fetch_schema(server_url: str) -> list | dict:
    """Fetch Gradio's JSON tool schema. A Gradio convenience endpoint, not part of the MCP protocol."""
    schema_url = server_url.replace("/sse", "/schema")
    print(f"Fetching schema from: {schema_url}")
    response = httpx.get(schema_url, timeout=10)
    response.raise_for_status()  # Raise an exception for 4xx/5xx responses
    return response.json()


def build_mcp_server(streamable_http: bool = False):
    """Create the MCP client connection the agent will use."""
    if streamable_http:
        return MCPServerStreamableHttp(
            {"url": MCP_STREAMABLE_HTTP, "timeout": 30},
            name="AI Tutor",
            client_session_timeout_seconds=60,
        )
    # The course passed "name" and "client_session_timeout_seconds" inside the params dict,
    # where the SDK ignores them, so tool calls got the 5-second default session timeout.
    # Both are constructor arguments.
    return MCPServerSse(
        {"url": MCP_BASE, "timeout": 30},  # timeout: seconds for the HTTP request to the server
        name="AI Tutor",
        client_session_timeout_seconds=60,  # seconds to wait for each MCP response, e.g. a tool call
    )


def build_agent(mcp_server) -> Agent:
    # No tools= list: the agent's tools are whatever the MCP server advertises at run time
    return Agent(name="Smart Assistant", instructions=INSTRUCTIONS, model=MODEL, mcp_servers=[mcp_server])


def print_tool_calls(result) -> None:
    """List the MCP tools the agent called, from the run's input/output items."""
    for item in result.to_input_list():
        if "arguments" in item:
            print("Tool: ", item["name"])
            print("Arguments: ", item["arguments"])


async def run_conversation(agent: Agent, prompts: list[str], keep_history: bool = True):
    result = None
    for user_input in prompts:
        print(f"\nUser: {user_input}")
        if keep_history and result is not None:
            # Carry the whole conversation, including earlier tool calls and results
            new_input = result.to_input_list() + [{"role": "user", "content": user_input}]
        else:
            new_input = [{"role": "user", "content": user_input}]
        result = await Runner.run(starting_agent=agent, input=new_input)
        print(f"\nAssistant:\n{result.final_output}")
    return result


async def chat(agent: Agent) -> None:
    """The course's interactive loop."""
    result = None
    while True:
        user_input = input("User: ")
        if user_input.lower() in {"exit", "quit"}:
            break
        if result is not None:
            new_input = result.to_input_list() + [{"role": "user", "content": user_input}]
        else:
            new_input = [{"role": "user", "content": user_input}]
        result = await Runner.run(starting_agent=agent, input=new_input)
        print(f"\nAssistant:\n{result.final_output}\n")
    if result is not None:
        print_tool_calls(result)


async def main() -> None:
    streamable_http = "--streamable-http" in sys.argv

    # 1. Gradio's JSON schema (plain HTTP, Gradio-specific)
    print("--- Fetching AI Tutor Schema ---")
    print(json.dumps(fetch_schema(MCP_BASE), indent=2))
    print("\n" + "=" * 50 + "\n")

    mcp_server = build_mcp_server(streamable_http)
    await mcp_server.connect()  # opens the MCP session (initialize handshake)
    try:
        # 2. Capability discovery through the protocol itself
        print(f"--- Tools discovered over MCP ({'Streamable HTTP' if streamable_http else 'HTTP+SSE'}) ---")
        for tool in await mcp_server.list_tools():
            print(f"- {tool.name}: {tool.description}")

        agent = build_agent(mcp_server)
        if "--chat" in sys.argv:
            await chat(agent)
            return

        # 3. Scripted conversation with history
        print("\n=== Conversation with history ===")
        result = await run_conversation(agent, DEMO_PROMPTS, keep_history=True)
        print("\n--- MCP tools called ---")
        print_tool_calls(result)

        # 4. Practice: without history, "a quiz" no longer knows the topic was iPhones
        print("\n=== Practice: the same turns without history ===")
        await run_conversation(agent, DEMO_PROMPTS, keep_history=False)
    finally:
        await mcp_server.cleanup()  # close the MCP session


if __name__ == "__main__":
    asyncio.run(main())
