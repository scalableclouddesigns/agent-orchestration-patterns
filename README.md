# Agentic AI orchestration patterns

My learning repo for agentic AI. Over about two weeks I built small, workshop-style prototypes of the common orchestration patterns (chains, routing, tool loops, agents as tools, handoffs, group chats, crews, MCP) across five frameworks and n8n. None of it is production code. The point was to see how each pattern behaves when it runs, what it costs, and how I'd build it on AWS.

## Why I built this

I'm a Cloud Solutions Architect, mostly on AWS. Customers now ask me which agent framework or pattern they should use, and I wanted to answer from having built them rather than from diagrams. I also wanted to keep up with a field that changes monthly, get the recommendation right the first time, and save customers money. A pattern that's more autonomous than the problem needs pays for model calls that add nothing, so I wanted to be able to point at the simplest pattern that works and explain why.

## The patterns, side by side

"In this repo" links to where I built each one. The AWS column is design, not something I deployed. Nothing in this repo runs on AWS.

| Pattern | What it's for | When I'd use it | Main risk | Rough AWS mapping | In this repo |
|---|---|---|---|---|---|
| Single agent, with or without memory | One role, text in and text out, follow-up questions | Q&A, classification, drafting, validation | Full history is resent every turn, so tokens grow. In-memory sessions vanish on restart | Bedrock `Converse` from Lambda, history in DynamoDB or AgentCore Memory | [01](01-OPENAI-SINGLE-AGENT/) |
| Tool-use loop | The model decides which tool to call and loops until it has an answer | One role that needs live data or has to take an action | The loop has no natural end, and tools run with your credentials | Bedrock tool use or a Bedrock Agent with action groups on Lambda | [01](01-OPENAI-SINGLE-AGENT/), [04](04-LANGGRAPH/), [07](07-N8N/) |
| Prompt chaining | A fixed sequence of LLM steps with typed hand-offs | The steps are known in advance | Context grows down the chain, and one bad step feeds the rest | Step Functions calling Bedrock per state, or Bedrock Flows | [02](02-OPENAI-MULTI-AGENTS/), [04](04-LANGGRAPH/), [05](05-CREWAI/) |
| Routing | An LLM classifies, then deterministic logic picks the branch | Triage where each category needs different tools | Misclassification sends work to the wrong branch | Classifier call, then a Step Functions `Choice` state | [07](07-N8N/) lesson 18 |
| Orchestrator-workers (agents as tools) | One agent stays in charge and calls specialist agents | The work needed depends on the request | Fan-out makes cost hard to predict | Bedrock Agents multi-agent collaboration (supervisor) | [02](02-OPENAI-MULTI-AGENTS/) |
| Handoff | Control passes to a specialist that owns the rest of the conversation | Front-door triage to specialists | The whole history moves by default, PII included | Bedrock multi-agent "supervisor with routing" | [02](02-OPENAI-MULTI-AGENTS/) |
| Input guardrail | A separate check before the expensive work | Any agent facing users | False positives, and a guardrail running in parallel may already have spent money | Bedrock Guardrails (denied topics, `ApplyGuardrail`) | [02](02-OPENAI-MULTI-AGENTS/) |
| Group chat with a human in the loop | Agents take turns and an LLM picks who speaks next | Brainstorming and review panels | The least predictable pattern, and every round costs more | No managed equivalent I'd reach for. Approvals as Step Functions `waitForTaskToken` | [03](03-AUTOGEN/) |
| Role-based crew that writes code | A team of roles in a fixed order, agents writing and running code | Analysis pipelines with known stages | `exec()` of LLM-written code, and agents quietly working around a bad spec | AgentCore Code Interpreter, or a Fargate task per run | [05](05-CREWAI/) |
| Tools over MCP | Tools served once and discovered at run time | When a second consumer needs the same tool | A new network trust boundary, with auth, timeouts and tool descriptions to review | AgentCore Gateway, or an MCP server on ECS behind API Gateway | [06](06-MCP-SERVERS/) |
| Event-triggered workflow agent | An agent that runs on events and writes to systems | Inbox, ticket and calendar automation | Anyone who can send the event can put text in front of an agent with write tools | EventBridge or SES receipt rules, then Lambda or Step Functions with Bedrock | [07](07-N8N/) |

## How I'd choose a pattern

I start at the top of this list and only move down when the problem forces me to.

1. One model call with a good prompt and a structured output. Plenty of "agent" requests are a classification or an extraction.
2. The same call with one or two tools and a hard turn limit. This covers most "look something up, then answer" cases.
3. A fixed workflow: a chain, or a classifier followed by a deterministic router. If I can write the steps on a whiteboard, the code should fix the order, not the model. Cost and latency are then roughly the sum of the steps.
4. Orchestrator-workers or handoffs, when the route really does change per request. From here on I want traces, turn limits and guardrails before anyone calls it done.
5. Conversational or crew-style multi-agent setups, for open-ended work with a person in the loop. I haven't seen a case where I'd put one of these unattended in front of customers.

The test I use at each step: can I say what the extra autonomy buys, and what it costs per request? If not, I stay one level up.

## Taking this to customer conversations

In discovery, the first thing I ask is whether the customer can write the process down. If they can, it's a workflow with LLM steps, and on AWS that usually means Step Functions calling Bedrock, which their ops team already knows how to monitor and retry. A Bedrock Agent or AgentCore only comes in when the model has to choose tools itself.

Next I ask what happens when the agent is wrong. Read-only tools and write tools are different conversations. Anything that sends email, books a meeting or changes a record needs an approval step, and in this repo that's where the risk jumped (n8n lessons 16 to 18).

Then volume and latency. Every agent hop is another model call. A request in [Module 02](02-OPENAI-MULTI-AGENTS/) lesson 5 fans out to a guardrail, a planner, a writer and up to three specialists. That's fine for a research report and wrong for a high-volume chat widget.

Then data. Where do prompts, traces and tool outputs go? Hosted tools and default-on tracing send data off the customer's account, and that's a security review item, not a footnote.

Last, I ask for a baseline: the non-AI version, or a set of known answers. [Module 05](05-CREWAI/) compares an agent crew to a plain scikit-learn script, and that comparison is the only reason I could tell the agents' numbers came from different preprocessing.

<!-- TODO: add one real (sanitised) example of a customer conversation where this changed the recommendation, if you have one. -->

## Modules

The repo is organised by framework. Each module README covers the patterns it contains, how they behave, how I'd build them on AWS and what I learned.

| Module | Framework | Patterns |
|---|---|---|
| [01-OPENAI-SINGLE-AGENT](01-OPENAI-SINGLE-AGENT/) | OpenAI Agents SDK 0.2.2 | Single agent, memory, tool-use loop, hosted tools |
| [02-OPENAI-MULTI-AGENTS](02-OPENAI-MULTI-AGENTS/) | OpenAI Agents SDK 0.2.2 | Prompt chaining in code, agents as tools, handoffs, input guardrails |
| [03-AUTOGEN](03-AUTOGEN/) | AutoGen 0.2 API (`ag2==0.14.0`) | Two-agent chat, multi-provider agents, group chat with a human in the loop |
| [04-LANGGRAPH](04-LANGGRAPH/) | LangGraph 1.3.1 | Linear graph (chain), tool-calling loop as an explicit graph |
| [05-CREWAI](05-CREWAI/) | CrewAI 1.15.52 | Sequential role-based crew with agent-written code, against a deterministic baseline |
| [06-MCP-SERVERS](06-MCP-SERVERS/) | Gradio MCP server, OpenAI Agents SDK client | Tools served over MCP and discovered at run time |
| [07-N8N](07-N8N/) | n8n (low-code) | Event-triggered agents, structured output, routing with a Switch |

Modules 05 and 06 use lesson numbers 19 to 22 because the course ran n8n (lessons 12 to 18) before them.

## Running it

Python 3.10+ for Modules 01, 02 and 06. The others need their own virtual environments because their `openai` requirements clash (see below).

```bash
git clone https://github.com/<github-username>/agent-orchestration-patterns.git
cd agent-orchestration-patterns

python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env     # then add your own keys

python 01-OPENAI-SINGLE-AGENT/01-SIMPLE-AGENT/simple_agent.py
```

| Module | Environment | Python |
|---|---|---|
| 01, 02, 06 | root `.venv`, `requirements.txt` | 3.10+ |
| 03 | `.venv-autogen`, `03-AUTOGEN/requirements.txt` | 3.10+ |
| 04 | `.venv-langgraph`, `04-LANGGRAPH/requirements.txt` | 3.11+ |
| 05 | `.venv-crewai`, `05-CREWAI/requirements.txt` | 3.12 or 3.13 |
| 07 | none, import the JSON into n8n | n/a |

Every script runs from the repo root, and each module README has its own commands. Each lesson also has a notebook (`jupyter lab`).

| Variable | Used by |
|---|---|
| `OPENAI_API_KEY` | every module |
| `TAVILY_API_KEY` | 01 step 3, 02, 04 lessons 10 and 11 |
| `GOOGLE_API_KEY`, `ANTHROPIC_API_KEY` | 03 lessons 7 and 8 |
| `AMADEUS_CLIENT_ID`, `AMADEUS_CLIENT_SECRET` | 04 lesson 11, optional (mock tools are used without them) |
| `LANGSMITH_*`, `CREWAI_*`, `GRADIO_ANALYTICS_ENABLED`, `N8N_*` | optional, commented out in `.env.example` |

`.env` is git-ignored.

## Tearing it down

There's no cloud infrastructure to remove. The things that keep costing or exposing something after a session are the Module 06 MCP server (stop it with Ctrl+C, because it has no auth and spends OpenAI credits on every call), the n8n workflows (deactivate them, or the Gmail trigger keeps polling and the lesson 18 agent keeps sending email) and the Google OAuth grants n8n holds (revoke them in your Google account).

<!-- TODO: total API spend for the two weeks, if you know it (OpenAI, Tavily, Google, Anthropic dashboards). -->

## What broke along the way

The dependencies fought each other first. `openai-agents==0.2.2` needs `openai<2`, `ag2==0.14.0` needs `openai>=2.44`, `langchain-openai` 1.8.8 needs `openai>=2.45`, and `crewai` 1.15.52 needs `openai>=2.30,<3` and Python 3.12+. That's why there are four virtual environments.

Models and APIs kept disappearing. By the time I ran the course code, `gpt-3.5-turbo`, `gemini-2.0-flash`, `claude-3-5-sonnet-20240620`, `claude-3-7-sonnet-20250219` and `gpt-4.5-preview` had been shut down, and most of the remaining OpenAI models in the course are listed for shutdown on 14 January 2027. Amadeus closed its free flight and hotel APIs on 17 July 2026, so the LangGraph travel agent runs on mock tools. n8n 3.0 removed the SerpApi node that lesson 13 used.

Some frameworks changed under the course. `pyautogen` now installs a different framework, and Microsoft archived AutoGen. CrewAI 1.x rejects the LangChain model object the course passed in. And in the MCP client, the course's 60-second timeout sat in a dict the SDK never reads, so every tool call actually ran with a 5-second default.

Each module README has the details.

## What's missing

- Nothing is deployed on AWS. The AWS sections are designs.
- Modules 05 and 06 were checked end to end offline, with a stand-in LLM, but not against the real API. The n8n workflows import cleanly into n8n 2.50.9 but haven't been run with live credentials.
- There are no automated tests or evaluation sets, apart from the Module 05 baseline.
- No persistence or approval steps: no LangGraph checkpointer or `interrupt()`, and no n8n human-in-the-loop nodes.

### Patterns I haven't built yet

Parallelization (sectioning and voting), evaluator-optimizer, reflection, plan-and-execute with replanning, and a hierarchical supervisor (CrewAI `Process.hierarchical` or a LangGraph supervisor). A Bedrock-native version of one pattern end to end would also close the gap between the AWS columns and real code.

## What I learned

- Every framework has a loop limit (`max_turns`, `max_round`, `recursion_limit`, `max_iter`), and it's the real cost control. LangGraph's default is 10,007 steps, which isn't a limit at all.
- Fixed order beats autonomy whenever the steps are known. A chain or a graph has predictable cost, and each step can be tested and retried on its own.
- Let the LLM classify, but let deterministic code decide which tools are reachable. The n8n Switch in lesson 18 and the LangGraph conditional edge are the same idea.
- Keep a non-AI baseline. The CrewAI crew quietly worked around a flawed task spec and produced plausible numbers. Only the scikit-learn script told me they came from different preprocessing.
- A tool's description goes straight into the model's context. On an MCP server that makes it part of the security review.
- Model and API deprecations are an operations problem. Five of the course's models were gone before I started, and one third-party API shut down mid-course. Pin versions and keep model IDs in one place.

<!-- TODO: what changed in how you think about agent design after these two weeks (one or two sentences, in your words). -->

Each module README has its own "What I learned" section.

## Sources

Each module README lists the documentation it was checked against (9 to 11 December 2026).

<!-- TODO: Connect line (name and LinkedIn) left out for now. -->
