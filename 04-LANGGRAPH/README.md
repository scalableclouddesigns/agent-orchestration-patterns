# Module 04: agent workflows as explicit graphs with LangGraph

Three lessons with LangGraph 1.3.1: a fixed pipeline of LLM steps, then the agent tool loop drawn as a graph, then a travel agent with four tools and a Gradio chat UI. A learning build. The thing I wanted to see was the agent loop that `Runner.run()` hides in Module 01, laid out as nodes and edges I can change.

## What it does

| Lesson | Folder | Pattern | Graph |
|---|---|---|---|
| 9 | [`09-LINEAR-WORKFLOW`](09-LINEAR-WORKFLOW/) | Prompt chaining | `summarize → translate → analyze_sentiment` |
| 10 | [`10-TOOL-CALLING-AGENT`](10-TOOL-CALLING-AGENT/) | Tool-use loop | `agent ⇄ action` |
| 11 | [`11-TRAVEL-AGENT`](11-TRAVEL-AGENT/) | Tool-use loop, four tools, streaming UI | `agent ⇄ action` |

Lesson 9 summarises a text, translates the summary into Spanish and (in the practice solution) classifies the sentiment. Lesson 10 answers questions with Tavily search, a date tool and a small maths tool. Lesson 11 handles requests like "news about New York, travel advisories and the cheapest flight from Toronto".

## Pattern 1: prompt chaining as a graph (lesson 9)

```mermaid
graph LR
  S([start]) --> A[summarize] --> B[translate] --> C[analyze_sentiment] --> E([end])
```

### How it behaves

Each node is a plain function that takes a typed state (`TypedDict`), calls the LLM once and returns an update. The order is declared before anything runs, so the path can be reviewed, tested node by node and versioned. Cost and latency are the sum of the nodes. It's the same pattern as Module 02's lesson 4, but the chain is now a graph object LangGraph runs instead of code I call step by step.

Two small things in the course code: the second graph has no edge from `translate` to `END` (LangGraph finishes anyway, because nothing is left to run), and the sentiment practice classifies the original text instead of the translation it was asked to.

### On AWS (design, not deployed)

A Step Functions state machine with one Bedrock call per state does the same job. It has the advantage that the customer's ops team already knows how to monitor, retry and audit it. I'd use LangGraph instead when the team wants the workflow in Python next to the rest of their agent code. LangGraph runs on Bedrock models through `langchain-aws`.

## Pattern 2: tool-use loop as a graph (lessons 10 and 11)

```mermaid
graph TD
  S([start]) --> agent
  agent -.->|tool_calls present| action["action (ToolNode)<br/>tavily, date, flights, hotels"]
  agent -.->|no tool calls| E([end])
  action --> agent
  UI[Gradio ChatInterface] -->|"stream(..., recursion_limit=15)"| S
```

### How it behaves

The `agent` node is the LLM with tools bound. After every model call, a conditional edge (`should_continue`) checks whether the model asked for a tool. If it did, `ToolNode` runs it and the flow goes back to `agent`. If not, the graph ends. The model can ask for several tools in one turn, and lesson 11's combined requests (news, advisories and flights at once) are written to need that.

That conditional edge is the most useful thing in the module. Every tool call passes through it, so it's where an allow-list, an approval gate or a rate limit belongs. It also needs a bound. LangGraph's `recursion_limit` caps the number of steps, but the documented default from 1.1.4 is 10,007, which is no cost control at all. Lesson 11 sets it to 15 per request.

The travel agent has no memory. The graph is compiled without a checkpointer, so the `thread_id` in the config does nothing, and Gradio's history is never passed in. Every message starts a new conversation. In the chat UI, each yielded tool result replaces the previous one on screen rather than adding to it.

### On AWS (design, not deployed)

For a real booking flow, which runs a long time and needs approvals, I'd compile the graph with the Postgres checkpointer on Aurora PostgreSQL so state survives between steps, and put an `interrupt()` in front of any tool that spends money. The graph pauses, a person approves, and it resumes on any worker with the same `thread_id`. I'd host it on AgentCore Runtime or ECS Fargate, use Bedrock for the model, and wrap each third-party API behind a tool with a fallback, the way the mocks work here.

## Running it

This module needs its own virtual environment and Python 3.11+. `langchain-openai` 1.8.8 needs `openai>=2.45`, which clashes with both earlier modules.

```bash
python -m venv .venv-langgraph
# Windows: .venv-langgraph\Scripts\activate    macOS/Linux: source .venv-langgraph/bin/activate
pip install -r 04-LANGGRAPH/requirements.txt

python 04-LANGGRAPH/09-LINEAR-WORKFLOW/linear_workflow.py
python 04-LANGGRAPH/10-TOOL-CALLING-AGENT/tool_calling_agent.py
python 04-LANGGRAPH/11-TRAVEL-AGENT/travel_agent.py          # all demos
python 04-LANGGRAPH/11-TRAVEL-AGENT/travel_agent.py --ui     # Gradio chat UI
```

Lesson 9 needs `OPENAI_API_KEY`. Lessons 10 and 11 also need `TAVILY_API_KEY`. `AMADEUS_CLIENT_ID` and `AMADEUS_CLIENT_SECRET` are optional: without them, lesson 11 uses mock flight and hotel tools whose results are labelled `MOCK DATA`. LangSmith tracing is off unless you set `LANGSMITH_TRACING=true` and `LANGSMITH_API_KEY`.

The scripts print each graph with `draw_mermaid()`. The notebooks use `draw_mermaid_png()`, which sends the graph definition to the mermaid.ink web service by default.

## Tearing it down

Stop the Gradio UI with Ctrl+C. Nothing else to remove.

## What broke along the way

Amadeus shut down its free Self-Service APIs on 17 July 2026, which broke lesson 11's flight and hotel tools. I kept the course's tools as written and added mocks with the same names and arguments, switched on when the Amadeus keys are missing (`os.getenv` instead of `os.environ[...]`, so a missing key no longer crashes).

`gpt-3.5-turbo` in lesson 9 was shut down on 23 October 2026, so it now uses `gpt-5.6-terra`. Gradio 6.33 raised a `TypeError` on the course's `show_copy_button` and `bubble_full_width` arguments, and `TavilySearchResults` from `langchain-community` is deprecated (the package is being sunset). The lesson prompts also ask for 2025 travel dates, which a real flight API would now reject.

## What's missing / what I'd change

No checkpointer, no `interrupt()`, no subgraphs and no supervisor. The course doesn't use them, and I only read about them. The travel agent should have memory and an approval step before anything that books. I'd also replace `TavilySearchResults` with `TavilySearch` from `langchain-tavily`.

## What I learned

- A LangGraph graph is a declared, reviewable workflow. Each node is a function over a typed state, so the order of steps is fixed before anything runs.
- The agent loop that `Runner.run()` hides becomes two nodes and a conditional edge. That routing edge is the natural place for policy, approvals and limits.
- A stateless graph has no memory, even with a `thread_id`, until you add a checkpointer. The config looks stateful, and nothing warns you that it isn't.
- Third-party APIs retire too. Amadeus's free tier shut down mid-2026, and wrapping it behind a tool interface meant a mock could stand in without touching the graph.

<!-- TODO: how many tool calls did a typical lesson 11 request make, and did recursion_limit=15 ever get hit? Anything that surprised you about how the model chose between tools? -->

## Sources

Checked on 10 December 2026.

- LangGraph docs: [Graph API](https://docs.langchain.com/oss/python/langgraph/graph-api) (`recursion_limit`), [Persistence](https://docs.langchain.com/oss/python/langgraph/persistence), [Interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts), [Visualization](https://docs.langchain.com/oss/python/langgraph/graph-api-visualize.md)
- LangSmith: [Observability quickstart](https://docs.langchain.com/langsmith/observability-quickstart.md)
- PyPI: [langgraph](https://pypi.org/project/langgraph/), [langchain-openai](https://pypi.org/project/langchain-openai/), [langchain-community](https://pypi.org/project/langchain-community/), [langchain-tavily](https://pypi.org/project/langchain-tavily/)
- Amadeus shutdown: [PhocusWire](https://www.phocuswire.com/amadeus-shut-down-self-service-apis-portal-developers)
- OpenAI [deprecations](https://developers.openai.com/api/docs/deprecations), Gradio [Chatbot docs](https://www.gradio.app/docs/gradio/chatbot)
