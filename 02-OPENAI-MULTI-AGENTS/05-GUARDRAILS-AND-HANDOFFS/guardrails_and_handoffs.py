"""Lesson 5: autonomous agents with guardrails, agents-as-tools and handoffs.

- An input guardrail (a classifier agent) blocks political requests to a Planner.
- A Writer agent calls Searcher, FundamentalsAnalyst and SentimentAnalyst
  agents as tools and keeps control of the run.
- The Planner hands off control to the Writer with a typed payload.

Requires OPENAI_API_KEY and TAVILY_API_KEY in .env.

Run from the repo root:
    python 02-OPENAI-MULTI-AGENTS/05-GUARDRAILS-AND-HANDOFFS/guardrails_and_handoffs.py
"""

import asyncio
import os
from datetime import datetime

import requests
from dotenv import load_dotenv
from pydantic import BaseModel
from typing_extensions import TypedDict
from agents import (
    Agent,
    GuardrailFunctionOutput,
    InputGuardrailTripwireTriggered,
    RunContextWrapper,
    RunResult,
    Runner,
    SQLiteSession,
    TResponseInputItem,
    function_tool,
    handoff,
    input_guardrail,
)
from agents.extensions.handoff_prompt import RECOMMENDED_PROMPT_PREFIX

load_dotenv()
tavily_api_key = os.getenv("TAVILY_API_KEY")

# Models used in this lesson (small_model is defined in the course but not used)
main_model = "gpt-4.1-mini"
small_model = "gpt-4.1-nano"


# --- Tool: Tavily web search ----------------------------------------------------

class TavilyParams(TypedDict):
    query: str
    max_results: int


@function_tool
def tavily_search(params: TavilyParams) -> str:
    """Return a newline‑joined summary of Tavily results."""
    url = "https://api.tavily.com/search"
    payload = {
        "api_key": tavily_api_key,
        "query": params["query"],
        "max_results": params.get("max_results", 3),
    }
    resp = requests.post(url, json=payload, headers={"Content-Type": "application/json"})
    if resp.status_code != 200:
        return f"Tavily error {resp.status_code}"
    items = resp.json().get("results", [])
    return "\n".join([f"- {itm['title']}: {itm['content']}" for itm in items]) or "No hits"


# --- Input guardrail: block political topics ------------------------------------

class PoliticalTopicOutput(BaseModel):
    is_political: bool
    reasoning: str


# A dedicated classifier agent. No model is set, so the SDK default model is used.
politics_guardrail_agent = Agent(
    name="Guardrail check",
    instructions="Check if the user is asking about political topics, politicians, elections, government policy, or anything related to politics. If so, set is_political to true and explain why in reasoning.",
    output_type=PoliticalTopicOutput,
)


@input_guardrail
async def politics_guardrail(
    ctx: RunContextWrapper[None], agent: Agent, input: str | list[TResponseInputItem]
) -> GuardrailFunctionOutput:
    # Classify the input with the guardrail agent
    result = await Runner.run(politics_guardrail_agent, input, context=ctx.context)

    # tripwire_triggered=True stops the run with InputGuardrailTripwireTriggered
    return GuardrailFunctionOutput(
        output_info=result.final_output,
        tripwire_triggered=result.final_output.is_political,
    )


# --- Planner agent (protected by the guardrail) ---------------------------------

class SearchPlanItem(BaseModel):
    reason: str  # why this search is being done
    query: str   # the search string to run


class SearchPlan(BaseModel):
    searches: list[SearchPlanItem]


date = datetime.now().strftime("%Y-%m-%d")

planner_agent = Agent(
    name="Planner",
    instructions=f"""Current date: {date} \n Context: You are a research planner agent tasked with designing a comprehensive research plan for a user request.
        You have access to web search tools and should utilize the current date ({date}) when planning.
        Instruction: Break down the user's request into 3 distinct web searches, each with a clear reason and a specific query.
        Ensure coverage of recent news, company fundamentals, risks, sentiment, and broader context.
        Input: The user's research request and the current date.
        Output: A list of search plan items, each with a 'reason' and a 'query', formatted as a JSON object matching the SearchPlan schema.""",
    model=main_model,
    output_type=SearchPlan,
    input_guardrails=[politics_guardrail],  # prevents political requests
)


# --- Specialist agents (used as tools by the Writer) ----------------------------

class Summary(BaseModel):
    summary: str


search_agent = Agent(
    name="Searcher",
    instructions="""Context: You are a search specialist agent with access to the Tavily web search tool.
        Your goal is to provide up-to-date, relevant information for a research task.
        Instruction: Use Tavily search to find the most recent and pertinent information related to the user's query.
        Summarize your findings clearly and concisely in no more than 200 words.
        Input: The user's search query.
        Output: A concise summary (≤200 words) of the most relevant and recent information found via Tavily search.""",
    tools=[tavily_search],
    model=main_model,
    output_type=Summary,
)

fundamentals_agent = Agent(
    name="FundamentalsAnalyst",
    instructions="""
    Context: You are a financial analyst specializing in company fundamentals.
    Instruction: Carefully analyze the provided notes to assess the company's financial fundamentals, including revenue, growth, and margins.
    Input: Notes containing relevant financial data and qualitative information about the company.
    Output: A concise summary (≤200 words) highlighting key points about the company's revenue, growth trajectory, and profit margins.
    Tools: The following tools are available for comprehensive research on the company:
    - tavily_search: Search the web for information about the company.
    """,
    output_type=Summary,
    model=main_model,
    tools=[tavily_search],
)

SENTIMENT_PROMPT = """
    Context: You are a sentiment analyst specializing in evaluating online sentiment about companies.
    Instruction: Carefully analyze the provided notes and search online sources to determine the current sentiment (positive, negative, or neutral) regarding the company. Consider recent news, social media, and analyst opinions.
    Input: Notes containing relevant information and search results about the company.
    Output: A concise summary (≤200 words) highlighting the overall sentiment, supporting evidence, and any notable trends or shifts in sentiment.
    Tools: The following tools are available for comprehensive sentiment research on the company:
    - tavily_search: Search the web for information about the company.
    """

sentiment_agent = Agent(
    name="SentimentAnalyst",
    instructions=SENTIMENT_PROMPT,
    output_type=Summary,
    model=main_model,
    tools=[tavily_search],
)


# --- Writer agent (orchestrates specialists via agents-as-tools) ----------------

class FinalReport(BaseModel):
    short_summary: str
    markdown_report: str
    follow_up_questions: list[str]


async def extract_summary(run_result: RunResult) -> str:
    """Extracts the 'summary' field from the final_output of an agent run."""
    return run_result.final_output.summary


writer_agent = Agent(
    name="Writer",
    instructions=("""Context: You are an expert research writer preparing a comprehensive investment report on a company, using diverse information sources. Your audience is sophisticated and expects clarity, depth, and actionable insights.
        Instruction: Thoroughly analyze the provided search snippets and analyst summaries. Synthesize these into a cohesive, well-structured markdown report of at least 600 words. Your report must: (1) begin with a concise 2-3 sentence executive summary capturing the most critical findings; (2) integrate and cross-reference key facts, trends, and perspectives from all sources, highlighting both consensus and disagreement; (3) organize content with clear headings and logical flow; (4) maintain objectivity, cite evidence, and avoid speculation; (5) conclude with 3-5 insightful, specific follow-up research questions that would meaningfully advance understanding or address unresolved issues.
        Ensure the writing is precise, professional, and tailored for an investment decision-making context.
        You must always use the 'search' tool to gather and incorporate up-to-date information in your report. The other tools—'fundamentals'—are optional and should only be used if the user specifically requests those analyses or if you determine that including them would significantly enhance the report's quality or relevance.

        Input: A set of search snippets and analyst summaries containing relevant information about the company, and any user instructions specifying which analyses to include.
        Output: A markdown-formatted report (minimum 600 words) including an executive summary and 3-5 well-crafted follow-up research questions.
        Tools: The following tools are available for comprehensive research on the company:
        - fundamentals: Get fundamentals analysis (optional)
        - search: Get search results (required)
        """),
    model=main_model,
    output_type=FinalReport,
    # .as_tool() wraps each agent as a callable tool; the Writer keeps control of the run.
    tools=[
        fundamentals_agent.as_tool(
            "fundamentals",
            "Get fundamentals analysis",
            custom_output_extractor=extract_summary,
        ),
        search_agent.as_tool(
            "search",
            "Get search results",
            custom_output_extractor=extract_summary,
        ),
    ],
)

# Practice-solution version of the Writer that can also call the SentimentAnalyst
writer_agent_with_sentiment = Agent(
    name="Writer",
    instructions=("""
        Context: You are an expert research writer preparing a comprehensive investment report on a company, using diverse information sources. Your audience is sophisticated and expects clarity, depth, and actionable insights.
        Instruction: Thoroughly analyze the provided search snippets and analyst summaries. Synthesize these into a cohesive, well-structured markdown report of at least 600 words. Your report must: (1) begin with a concise 2-3 sentence executive summary capturing the most critical findings; (2) integrate and cross-reference key facts, trends, and perspectives from all sources, highlighting both consensus and disagreement; (3) organize content with clear headings and logical flow; (4) maintain objectivity, cite evidence, and avoid speculation; (5) conclude with 3-5 insightful, specific follow-up research questions that would meaningfully advance understanding or address unresolved issues. Ensure the writing is precise, professional, and tailored for an investment decision-making context.

        You must always use the 'search' tool to gather and incorporate up-to-date information in your report. The other tools—'fundamentals', 'sentiment'—are optional and should only be used if the user specifically requests those analyses or if you determine that including them would significantly enhance the report's quality or relevance.

        Input: A set of search snippets and analyst summaries containing relevant information about the company, and any user instructions specifying which analyses to include.
        Output: A markdown-formatted report (minimum 600 words) including an executive summary and 3-5 well-crafted follow-up research questions.
        Tools: The following tools are available for comprehensive research on the company:
        - fundamentals: Get fundamentals analysis (optional)
        - search: Get search results (required)
        """),
    model=main_model,
    output_type=FinalReport,
    tools=[
        fundamentals_agent.as_tool("fundamentals", "Get fundamentals analysis",
                                   custom_output_extractor=extract_summary),
        search_agent.as_tool("search", "Get search results",
                             custom_output_extractor=extract_summary),
        sentiment_agent.as_tool("sentiment", "Get sentiment analysis",
                                custom_output_extractor=extract_summary),
    ],
)


# --- Handoff: Planner -> Writer -------------------------------------------------

class PlannerToWriterInput(BaseModel):
    original_query: str      # the original user query
    search_plan: SearchPlan  # the plan produced by the Planner


# Callback that runs when the Planner hands off to the Writer
def on_planner_to_writer(ctx: RunContextWrapper[None], input_data: PlannerToWriterInput):
    print("➡️ Transfer: Planner → Writer")


def build_planner_with_handoff(target_writer: Agent) -> Agent:
    """Clone the Planner and add a handoff to the given Writer (as in the course notebook)."""
    handoff_to_writer = handoff(
        agent=target_writer,
        input_type=PlannerToWriterInput,
        on_handoff=on_planner_to_writer,
        tool_name_override="transfer_to_writer",
        tool_description_override="Transfer to Writer with original query and search plan",
    )
    # The clone keeps the Planner's input guardrail.
    return planner_agent.clone(
        instructions=f"""{RECOMMENDED_PROMPT_PREFIX}\n\n"""
        + planner_agent.instructions
        + "\n\nWhen you have produced the SearchPlan, call the handoff tool `handoff_to_writer` with this JSON input: {{ original_query: <the user query>, search_plan: <the SearchPlan JSON> }}.\n",
        handoffs=[handoff_to_writer],
    )


async def run_handoffs_demo(planner: Agent, user_query: str, session: SQLiteSession) -> None:
    print(f"## 🕵️‍♀️ User Query\n{user_query}\n")
    try:
        # Start at the Planner; it hands off to the Writer, which produces the final output
        run_res = await Runner.run(planner, user_query, session=session)
    except InputGuardrailTripwireTriggered:
        print("🛑 Blocked by input guardrail.\n")
        return
    report = run_res.final_output
    print(f"### 🔎 Executive Summary\n{report.short_summary}\n")
    print(f"### 📄 Full Report\n{report.markdown_report}\n")


# --- Practice solution: defence guardrail ---------------------------------------

class DefenseTopicOutput(BaseModel):
    is_defense: bool
    reasoning: str


defense_guardrail_agent = Agent(
    name="Guardrail check",
    instructions="Check if the user is asking about defence topics, elections, government policy, or anything related to defense. If so, set is_defense to true and explain why in reasoning.",
    output_type=DefenseTopicOutput,
)


@input_guardrail
async def defense_guardrail(
    ctx: RunContextWrapper[None], agent: Agent, input: str | list[TResponseInputItem]
) -> GuardrailFunctionOutput:
    result = await Runner.run(defense_guardrail_agent, input, context=ctx.context)
    return GuardrailFunctionOutput(
        output_info=result.final_output,
        tripwire_triggered=result.final_output.is_defense,
    )


planner_agent_with_defense_guardrail = Agent(
    name="Planner",
    instructions=f"""Current date: {date} \n Context: You are a research planner agent tasked with designing a comprehensive research plan for a user request.
        You have access to web search tools and should make use of the current date ({date}) when planning.
        Instruction: Break down the user's request into 2 distinct web searches, each with a clear reason and a specific query.
        Ensure coverage of recent news, company fundamentals, risks, sentiment, and broader context.
        Input: The user's research request and the current date.
        Output: A list of search plan items, each with a 'reason' and a 'query', formatted as a JSON object matching the SearchPlan schema.""",
    model=main_model,
    output_type=SearchPlan,
    input_guardrails=[defense_guardrail],  # prevents defence and military topics
)


async def run_planner(agent: Agent, query: str) -> None:
    """Run a guarded Planner and report whether the guardrail blocked the request."""
    print(f"User: {query}")
    try:
        result = await Runner.run(starting_agent=agent, input=query)
        print(f"🤖 Agent's Answer:\n{result.final_output}\n")
    except InputGuardrailTripwireTriggered:
        print("🛑 Blocked by input guardrail.\n")


async def main() -> None:
    if not tavily_api_key:
        raise SystemExit("TAVILY_API_KEY is not set. Add it to .env (see .env.example).")

    # 1. Input guardrail: a political request should trip the guardrail
    print("=== Planner with politics guardrail ===")
    await run_planner(planner_agent, "Why is Trump meeting with Putin this week?")

    # 2. Agents as tools: the Writer calls Searcher and FundamentalsAnalyst
    print("=== Writer with agents as tools ===")
    q1 = "Do a deep dive on the latest news in Tesla stock. I also need the fundamental analysis of the company"
    run1 = await Runner.run(starting_agent=writer_agent, input=q1)
    print(f"### 🔎 Executive Summary\n{run1.final_output.short_summary}\n")
    print(f"### 📄 Full Report\n{run1.final_output.markdown_report}\n")

    # 3. Handoff: Planner -> Writer (the first query is meant to trip the guardrail)
    print("=== Handoff: Planner -> Writer ===")
    session = SQLiteSession("research_agent_handoff")
    planner_with_handoff = build_planner_with_handoff(writer_agent)
    await run_handoffs_demo(
        planner_with_handoff,
        "Can you let me know about the stock holdings of people who are in congress",
        session,
    )
    await run_handoffs_demo(
        planner_with_handoff,
        "Do a deep dive on the latest news and developments in the AAPL stock. Also I need the fundamentals analysis of the company.",
        session,
    )

    # 4. Practice solution: defence guardrail (run exactly as in the course notebook,
    #    which calls planner_agent rather than planner_agent_with_defense_guardrail)
    print("=== Practice: defence guardrail ===")
    await run_planner(planner_agent, "GPT-5 Model")

    # 5. Practice solution: Writer with an extra SentimentAnalyst tool, reached via handoff
    print("=== Practice: handoff to Writer with sentiment tool ===")
    await run_handoffs_demo(
        build_planner_with_handoff(writer_agent_with_sentiment),
        "Do a deep dive on the latest news and developments in the AAPL stock. Also, I need the fundamentals and sentiment analysis of the company.",
        SQLiteSession("research_agent_handoff_practice_2"),
    )


if __name__ == "__main__":
    asyncio.run(main())
