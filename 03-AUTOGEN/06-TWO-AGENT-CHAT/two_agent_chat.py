"""Lesson 06: two AutoGen agents in conversation (single model).

A Chief Marketing Officer agent and a Brand Marketer agent, both on OpenAI,
brainstorm a campaign for a sustainable shoe brand. The CMO starts the chat
with initiate_chat(), and max_turns limits how long they talk.

Uses the legacy AutoGen 0.2 API (`import autogen`) from ag2==0.14.0.
Install with: pip install -r 03-AUTOGEN/requirements.txt (separate venv from Modules 01-02)
Requires OPENAI_API_KEY in .env.

Run from the repo root:
    python 03-AUTOGEN/06-TWO-AGENT-CHAT/two_agent_chat.py
"""

import os
import warnings

import autogen
from dotenv import load_dotenv

warnings.filterwarnings("ignore")

load_dotenv()
openai_api_key = os.getenv("OPENAI_API_KEY")

# --- Model configuration --------------------------------------------------------

config_list_openai = [
    {
        "model": "gpt-4o-mini",  # listed for shutdown on 14 Jan 2027; replacement: gpt-6-luna
        "api_key": openai_api_key,
    }
]

llm_config_openai = {
    "config_list": config_list_openai,
    "temperature": 0.7,  # slightly higher temperature for creative marketing ideas
    "timeout": 120,
}

# --- Agents ---------------------------------------------------------------------

cmo_prompt = """You are the Chief Marketing Officer (CMO) of a new shoe brand (sustainable).
Provide high-level strategy, define target audiences, and guide the Marketer. Focus on the big picture. Be concise."""

brand_marketer_prompt = """You are the Brand Marketer for the shoe brand. Brainstorm creative, specific campaign ideas (digital, content, experiences).
Focus on tactics and details. Suggest KPIs for your ideas."""

# human_input_mode="NEVER": the agent always replies on its own
cmo_agent_openai = autogen.ConversableAgent(
    name="Chief_Marketing_Officer_OpenAI",
    system_message=cmo_prompt,
    llm_config=llm_config_openai,
    human_input_mode="NEVER",
)

brand_marketer_agent_openai = autogen.ConversableAgent(
    name="Brand_Marketer_OpenAI",
    system_message=brand_marketer_prompt,
    llm_config=llm_config_openai,
    human_input_mode="NEVER",
)

# Practice solution: a third agent with the same configuration
social_media_prompt = """You are the Social Media Strategist for a new sustainable shoe brand.
            Develop creative social media posts, suggest platforms, posting times, and engagement strategies.
            Work with the Brand Marketer and CMO."""

social_media_agent_openai = autogen.ConversableAgent(
    name="Social_Media_OpenAI",
    system_message=social_media_prompt,
    llm_config=llm_config_openai,
    human_input_mode="NEVER",
)

initial_task_message = """
Context: We're launching a new sustainable shoe line and need campaign ideas
Instruction: Brainstorm a campaign concept with specific elements
Input: Our sustainable, futuristic shoe brand needs marketing direction
Output: A concise campaign concept with the following structure:
Brand Marketer, let's brainstorm initial campaign ideas for our new sustainable shoe line.
Give me a distinct campaign concept. Outline: core idea, target audience, primary channels, and 1-2 KPIs. Keep it concise. Try to arrive at a final answer in 2-3 turns.
"""


def print_chat_history(chat_result) -> None:
    """Print each message in a ChatResult's chat_history."""
    for i in chat_result.chat_history:
        print(i["name"])
        print("_" * 100)
        print(i["content"])
        print("_" * 100)


def main() -> None:
    for name in [a.name for a in (cmo_agent_openai, brand_marketer_agent_openai, social_media_agent_openai)]:
        print(f"Agent '{name}' created (using OpenAI).")

    # 1. The CMO starts the conversation; max_turns caps the back-and-forth
    print("--- Starting Agent Conversation (OpenAI Only), Max Turns = 4 ---")
    chat_result_openai_only = cmo_agent_openai.initiate_chat(
        recipient=brand_marketer_agent_openai, message=initial_task_message, max_turns=4
    )
    print("--- Conversation Ended (OpenAI Only) ---\n")
    print_chat_history(chat_result_openai_only)

    # 2. Practice solution: a longer conversation
    print("\n--- Practice: Max Turns = 6 ---")
    cmo_agent_openai.initiate_chat(
        recipient=brand_marketer_agent_openai, message=initial_task_message, max_turns=6
    )


if __name__ == "__main__":
    main()
