"""Step 2: the same agent pattern, extended with conversation memory.

Asks a "Market Researcher" agent a question and a follow-up, first without
memory and then with an SQLiteSession, then runs a "Travel Planner" agent
that relies on the session to answer a follow-up.

Note: SQLiteSession("id") uses an in-memory SQLite database by default, so
history lasts only for the life of this process.

Run from the repo root:
    python 01-OPENAI-SINGLE-AGENT/02-AGENT-WITH-MEMORY/agent_with_memory.py
"""

import asyncio

from dotenv import load_dotenv
from agents import Agent, Runner, SQLiteSession

load_dotenv()  # reads OPENAI_API_KEY from .env

market_researcher_instructions = """
Context:
You are a market research assistant helping analyze companies, industries, and competitors.

Instructions:
When given a question, provide a short factual answer based on your knowledge.

Output:
Start with a verdict prefix: either "✅ FACT:" or "❌ UNKNOWN:"
Follow with a concise one-sentence explanation.
"""

travel_planner_instructions = """You are an assistant specializing in weekend travel planning.
Always suggest exactly ONE sunny (warm) destination for a quick getaway.
"""

market_researcher_agent = Agent(
    name="Market Researcher",
    instructions=market_researcher_instructions,
    model="gpt-4.1-mini",
)

travel_planner_agent = Agent(
    name="Travel Planner",
    instructions=travel_planner_instructions,
    model="gpt-5-mini",
)

Q1 = "What is the market share of Tesla in the US EV market?"
Q2 = "How does that compare to last year?"  # depends on the previous question


async def main() -> None:
    # 1. No memory: the follow-up question loses its context
    print("--- Without memory ---")
    print(f"You: '{Q1}'")
    resp1 = await Runner.run(starting_agent=market_researcher_agent, input=Q1)
    print(f"🤖 Agent:\n{resp1.final_output}\n")

    print(f"You: '{Q2}'")
    resp2 = await Runner.run(starting_agent=market_researcher_agent, input=Q2)
    print(f"🤖 Agent:\n{resp2.final_output}\n")

    # 2. With memory: the session stores the history and replays it on each run
    print("--- With SQLiteSession memory ---")
    session = SQLiteSession("conversation")

    response1 = await Runner.run(starting_agent=market_researcher_agent, input=Q1, session=session)
    print(f"You: '{Q1}'\n🤖 Agent:\n{response1.final_output}\n")

    response2 = await Runner.run(starting_agent=market_researcher_agent, input=Q2, session=session)
    print(f"You: '{Q2}'\n🤖 Agent:\n{response2.final_output}\n")

    # 3. Travel Planner: the follow-up refers to the destination suggested earlier
    print("--- Travel Planner ---")
    travel_session = SQLiteSession("travel_planner_session")

    travel_msg = "Please suggest one weekend destination within 5 hours flying from Toronto, Canada"
    resp1_travel = await Runner.run(
        starting_agent=travel_planner_agent, input=travel_msg, session=travel_session
    )
    print(f"Travel Planner:\n{resp1_travel.final_output}\n")

    followup_travel = "What are the visa requirements for Canadians to this destination?"
    resp2_travel = await Runner.run(
        starting_agent=travel_planner_agent, input=followup_travel, session=travel_session
    )
    print(f"Travel Planner:\n{resp2_travel.final_output}")


if __name__ == "__main__":
    asyncio.run(main())
