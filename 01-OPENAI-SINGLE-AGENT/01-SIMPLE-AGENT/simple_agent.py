"""Step 1: a simple, stateless agent built with the OpenAI Agents SDK.

Builds a "Fact Checker" agent, shows that it has no memory between runs,
and builds a second "Tweet Bot" agent.

Run from the repo root:
    python 01-OPENAI-SINGLE-AGENT/01-SIMPLE-AGENT/simple_agent.py
"""

import asyncio

from dotenv import load_dotenv
from agents import Agent, Runner

load_dotenv()  # reads OPENAI_API_KEY from .env

fact_checker_instructions = """
Context:
You are a fact-checker who verifies the accuracy of statements.

Instructions:
When given a statement, carefully analyze its factual accuracy using your knowledge.

Input:
You will receive a statement that requires fact-checking.

Output:
Respond with:
1. A verdict prefix: either "✅ TRUE:" or "❌ FALSE:"
2. A brief, one-sentence explanation justifying your conclusion
"""

tweet_bot_instructions = """
Instruction:
Write a short, engaging tweet (≤280 characters) about the given topic. The tweet must include at least one relevant emoji and one relevant hashtag.

Context:
You are **TweetBot**, a witty and creative social-media expert known for crafting viral tweets.

Input:
A topic provided by the user.

Output:
A single tweet (≤280 characters) about the topic, containing at least one relevant emoji and one relevant hashtag.
"""

fact_checker_agent = Agent(
    name="Fact Checker",
    instructions=fact_checker_instructions,
    model="gpt-4.1-mini",
)

tweet_bot_agent = Agent(
    name="Tweet Bot",
    instructions=tweet_bot_instructions,
    model="gpt-5-mini",
)


async def main() -> None:
    # 1. Fact-check a statement
    statement = "The Great Wall of India is visible from space with the naked eye."
    print(f"Asking the Fact Checker to verify: '{statement}'")
    response = await Runner.run(starting_agent=fact_checker_agent, input=statement)
    print(f"\n🤖 Agent's Response:\n{response.final_output}\n")

    # 2. No memory: each run is independent, so the agent cannot recall the previous message
    check_recall_statement = "What did we discuss in the last message?"
    response = await Runner.run(starting_agent=fact_checker_agent, input=check_recall_statement)
    print(f"🤖 Agent's Response:\n{response.final_output}\n")

    # 3. A second agent with different instructions and model
    topic = "The future of renewable energy"
    print(f"Asking Tweet Bot to write a tweet about: '{topic}'")
    tweet_response = await Runner.run(starting_agent=tweet_bot_agent, input=topic)
    print(f"\n🤖 Tweet Bot's Response:\n{tweet_response.final_output}")


if __name__ == "__main__":
    asyncio.run(main())
