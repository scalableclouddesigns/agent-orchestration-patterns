"""Lesson 08: a group chat with a human in the loop.

A UserProxyAgent represents you. A GroupChat brings you together with the
Gemini CMO and the OpenAI Brand Marketer (plus a Claude Social Media
Strategist in the practice solution). A GroupChatManager uses an LLM to pick
the next speaker. The chat ends when you type 'exit' or the round limit is reached.

This script is interactive: it prompts for your input in the terminal.
No code is executed by any agent (code_execution_config=False), so Docker is not needed.

Uses the legacy AutoGen 0.2 API (`import autogen`) from ag2==0.14.0.
Install with: pip install -r 03-AUTOGEN/requirements.txt (separate venv from Modules 01-02)
Requires OPENAI_API_KEY and GOOGLE_API_KEY in .env; ANTHROPIC_API_KEY for the Claude agent.

Run from the repo root:
    python 03-AUTOGEN/08-GROUP-CHAT-HUMAN-IN-THE-LOOP/group_chat_human_in_the_loop.py
"""

import os
import warnings

import autogen
from autogen import GroupChat, GroupChatManager
from dotenv import load_dotenv

warnings.filterwarnings("ignore")

load_dotenv()
openai_api_key = os.getenv("OPENAI_API_KEY")
google_api_key = os.getenv("GOOGLE_API_KEY")

# --- Model configurations (same as lesson 07) -----------------------------------

llm_config_openai = {
    "config_list": [{
        "model": "gpt-4o-mini",  # listed for shutdown on 14 Jan 2027; replacement: gpt-6-luna
        "api_key": openai_api_key,
    }],
    "temperature": 0.7,
    "timeout": 120,
}

llm_config_gemini = {
    "config_list": [{
        "model": "gemini-3.6-flash",  # course used gemini-2.0-flash (shut down 1 June 2026)
        "api_key": google_api_key,
        "api_type": "google",
    }],
    "temperature": 0.6,
    "timeout": 120,
}

llm_config_claude = {
    "config_list": [{
        "model": "claude-sonnet-5-5",  # course used claude-3-5-sonnet-20240620 (retired 28 Oct 2025)
        "api_key": os.getenv("ANTHROPIC_API_KEY"),
        "api_type": "anthropic",
    }],
    "temperature": 0.6,
    "timeout": 120,
}

# --- Agents (same prompts as lessons 06-07) -------------------------------------

cmo_prompt = """You are the Chief Marketing Officer (CMO) of a new shoe brand (sustainable).
Provide high-level strategy, define target audiences, and guide the Marketer. Focus on the big picture. Be concise."""

brand_marketer_prompt = """You are the Brand Marketer for the shoe brand. Brainstorm creative, specific campaign ideas (digital, content, experiences).
Focus on tactics and details. Suggest KPIs for your ideas."""

social_media_prompt = """You are the Social Media Strategist for a new sustainable shoe brand.
            Develop creative social media posts, suggest platforms, posting times, and engagement strategies.
            Work with the Brand Marketer and CMO."""

# As in the course, the group chat uses this lesson-06 Brand Marketer (OpenAI)
brand_marketer_agent_openai = autogen.ConversableAgent(
    name="Brand_Marketer_OpenAI",
    system_message=brand_marketer_prompt,
    llm_config=llm_config_openai,
    human_input_mode="NEVER",
)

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

# The User Proxy represents you: "ALWAYS" asks for your input on every turn
user_proxy_agent = autogen.UserProxyAgent(
    name="Human_User_Proxy",
    human_input_mode="ALWAYS",
    max_consecutive_auto_reply=1,
    is_termination_msg=lambda x: x.get("content", "").rstrip().lower() in ["exit", "quit", "terminate"],
    code_execution_config=False,  # this agent never executes code
    system_message="You are the human user interacting with a multi-model AI team (Gemini CMO, OpenAI Marketer). Guide the brainstorm. Type 'exit' to end.",
)


def print_chat_history(chat_result) -> None:
    """Print each message in a ChatResult's chat_history."""
    for i in chat_result.chat_history:
        print(i["name"])
        print("_" * 100)
        print(i["content"])
        print("_" * 100)


def main() -> None:
    print(f"Agent '{user_proxy_agent.name}' created for HIL with multi-model team.")
    print("--- Starting Human-in-the-Loop (HIL) Conversation (Multi-Model) ---")
    print("You will interact with Gemini CMO and OpenAI Marketer. Type 'exit' to end.")

    # Reset agents for a clean new session
    cmo_agent_gemini.reset()
    brand_marketer_agent_openai_mixed.reset()
    user_proxy_agent.reset()

    # 1. Group chat: the manager's LLM chooses who speaks next; max_round caps the chat
    groupchat = GroupChat(
        agents=[user_proxy_agent, cmo_agent_gemini, brand_marketer_agent_openai],
        messages=[],
        max_round=20,
    )
    group_manager = GroupChatManager(groupchat=groupchat, llm_config=llm_config_openai)

    # The manager opens the chat by sending this message to the human
    group_chat_result = group_manager.initiate_chat(
        recipient=user_proxy_agent,
        message="""Hello team!!""",
    )
    print("--- Conversation Ended (Human terminated or Max Turns) ---\n")
    print_chat_history(group_chat_result)

    # 2. Practice solution: add the Claude Social Media Strategist to the group
    print("\n--- Practice: group chat with a Claude Social Media Strategist ---")
    print(f"Agent '{social_media_agent_claude.name}' created (using Claude).")
    groupchat = GroupChat(
        agents=[user_proxy_agent, cmo_agent_gemini, brand_marketer_agent_openai, social_media_agent_claude],
        messages=[],
        max_round=10,
    )
    group_manager = GroupChatManager(groupchat=groupchat, llm_config=llm_config_openai)
    group_manager.initiate_chat(
        recipient=user_proxy_agent,
        message="""Let's develop a TikTok campaign for our shoes targeting Gen Z.
       CMO (Gemini): Please outline the strategic goals.
       Brand Marketer (OpenAI): Suggest a campaign hook.
       Social Media Strategist (Claude): Provide a social Media plan""",
        max_turns=10,
    )


if __name__ == "__main__":
    main()
