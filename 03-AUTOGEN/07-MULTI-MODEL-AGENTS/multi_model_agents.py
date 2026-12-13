"""Lesson 07: a multi-model agent team (Gemini + OpenAI, plus Claude in practice).

The same two-agent marketing chat as lesson 06, but the CMO now runs on Google
Gemini while the Brand Marketer stays on OpenAI. Each agent gets its own
llm_config, so a single conversation spans two model providers. Practice
solutions add a Claude-powered agent and a high-temperature rerun.

Uses the legacy AutoGen 0.2 API (`import autogen`) from ag2==0.14.0.
Install with: pip install -r 03-AUTOGEN/requirements.txt (separate venv from Modules 01-02)
Requires OPENAI_API_KEY and GOOGLE_API_KEY in .env; ANTHROPIC_API_KEY for the Claude agent.

Run from the repo root:
    python 03-AUTOGEN/07-MULTI-MODEL-AGENTS/multi_model_agents.py
"""

import os
import warnings

import autogen
from dotenv import load_dotenv

warnings.filterwarnings("ignore")

load_dotenv()
openai_api_key = os.getenv("OPENAI_API_KEY")
google_api_key = os.getenv("GOOGLE_API_KEY")

# --- Prompts (same as lesson 06) ------------------------------------------------

cmo_prompt = """You are the Chief Marketing Officer (CMO) of a new shoe brand (sustainable).
Provide high-level strategy, define target audiences, and guide the Marketer. Focus on the big picture. Be concise."""

brand_marketer_prompt = """You are the Brand Marketer for the shoe brand. Brainstorm creative, specific campaign ideas (digital, content, experiences).
Focus on tactics and details. Suggest KPIs for your ideas."""

social_media_prompt = """You are the Social Media Strategist for a new sustainable shoe brand.
            Develop creative social media posts, suggest platforms, posting times, and engagement strategies.
            Work with the Brand Marketer and CMO."""

initial_task_message = """
Context: We're launching a new sustainable shoe line and need campaign ideas
Instruction: Brainstorm a campaign concept with specific elements
Input: Our sustainable, futuristic shoe brand needs marketing direction
Output: A concise campaign concept with the following structure:
Brand Marketer, let's brainstorm initial campaign ideas for our new sustainable shoe line.
Give me a distinct campaign concept. Outline: core idea, target audience, primary channels, and 1-2 KPIs. Keep it concise. Try to arrive at a final answer in 2-3 turns.
"""


# --- Model configurations: one per provider -------------------------------------

def openai_config(temperature: float) -> dict:
    return {
        "config_list": [{
            "model": "gpt-4o-mini",  # listed for shutdown on 14 Jan 2027; replacement: gpt-6-luna
            "api_key": openai_api_key,
        }],
        "temperature": temperature,
        "timeout": 120,
    }


def gemini_config(temperature: float, timeout: int = 120) -> dict:
    return {
        "config_list": [{
            "model": "gemini-3.6-flash",  # course used gemini-2.0-flash (shut down 1 June 2026)
            "api_key": google_api_key,
            "api_type": "google",  # selects AutoGen's Google Gemini client
        }],
        "temperature": temperature,
        "timeout": timeout,
    }


llm_config_openai = openai_config(0.7)
llm_config_gemini = gemini_config(0.6)  # less randomness for the strategic CMO

# Practice solution: Claude via AutoGen's Anthropic client
llm_config_claude = {
    "config_list": [{
        "model": "claude-sonnet-5-5",  # course used claude-3-5-sonnet-20240620 (retired 28 Oct 2025)
        "api_key": os.getenv("ANTHROPIC_API_KEY"),
        "api_type": "anthropic",
    }],
    "temperature": 0.6,
    "timeout": 120,
}

# --- Agents: CMO on Gemini, Brand Marketer on OpenAI ----------------------------

cmo_agent_gemini = autogen.ConversableAgent(
    name="Chief_Marketing_Officer_Gemini",
    system_message=cmo_prompt,
    llm_config=llm_config_gemini,
    human_input_mode="NEVER",
)

brand_marketer_agent_openai_mixed = autogen.ConversableAgent(
    name="Brand_Marketer_OpenAI",
    system_message=brand_marketer_prompt,
    llm_config=llm_config_openai,
    human_input_mode="NEVER",
)

social_media_agent_claude = autogen.ConversableAgent(
    name="Social_Media_Claude",
    system_message=social_media_prompt,
    llm_config=llm_config_claude,
    human_input_mode="NEVER",
)


def print_chat_history(chat_result) -> None:
    """Print each message in a ChatResult's chat_history."""
    for i in chat_result.chat_history:
        print(i["name"])
        print("_" * 100)
        print(i["content"])
        print("_" * 100)


def main() -> None:
    print(f"Agent '{cmo_agent_gemini.name}' created (using Google Gemini).")
    print(f"Agent '{brand_marketer_agent_openai_mixed.name}' created (using OpenAI).")
    print(f"Agent '{social_media_agent_claude.name}' created (using Claude).")

    # 1. Multi-model conversation: Gemini CMO -> OpenAI Brand Marketer
    print("--- Starting Agent Conversation (Multi-Model: Gemini + OpenAI), Max Turns = 4 ---")
    chat_result_multi_model = cmo_agent_gemini.initiate_chat(
        recipient=brand_marketer_agent_openai_mixed,
        message=initial_task_message,
        max_turns=4,
    )
    print("--- Conversation Ended (Multi-Model) ---\n")
    print_chat_history(chat_result_multi_model)

    # 2. Practice solution: higher temperature and more turns.
    #    The course used temperature 1.6; ag2 0.14.0 rejects values above 1.0.
    print("\n--- Practice: higher temperature, Max Turns = 6 ---")
    cmo_hot = autogen.ConversableAgent(
        name="Chief_Marketing_Officer_Gemini",
        system_message=cmo_prompt,
        llm_config=gemini_config(1.0, timeout=15),
        human_input_mode="NEVER",
    )
    marketer_hot = autogen.ConversableAgent(
        name="Brand_Marketer_OpenAI",
        system_message=brand_marketer_prompt,
        llm_config=openai_config(1.0),
        human_input_mode="NEVER",
    )
    cmo_hot.initiate_chat(recipient=marketer_hot, message=initial_task_message, max_turns=6)


if __name__ == "__main__":
    main()
