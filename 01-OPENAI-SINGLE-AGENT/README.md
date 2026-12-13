# Module 01: single agent with the OpenAI Agents SDK

Three small steps that build one agent up from nothing: a stateless agent, the same agent with conversation memory, then an agent that calls tools. Workshop code using `openai-agents==0.2.2`, written to learn the basic loop that every later module builds on.

## What it does

| Step | Folder | Adds | Agents |
|---|---|---|---|
| 1 | [`01-SIMPLE-AGENT`](01-SIMPLE-AGENT/) | `Agent`, `Runner`, instructions | Fact Checker, Tweet Bot |
| 2 | [`02-AGENT-WITH-MEMORY`](02-AGENT-WITH-MEMORY/) | `SQLiteSession` | Market Researcher, Travel Planner |
| 3 | [`03-AGENT-WITH-TOOLS`](03-AGENT-WITH-TOOLS/) | `@function_tool` (Tavily search), hosted `CodeInterpreterTool` | Live Market Researcher, Analyst Agent |

The Fact Checker returns a TRUE or FALSE verdict with one sentence of reasoning. The Market Researcher gets a question and then "How does that compare to last year?", first without a session (it loses the thread) and then with one. The Analyst Agent looks up the current price of a Tesla Cybertruck in Canada with Tavily, then models import tariffs from 5% to 20% in OpenAI's hosted Code Interpreter.

## Pattern 1: single agent with memory

```mermaid
flowchart LR
  U[User input] --> R["Runner.run()"]
  S[(SQLiteSession<br/>in memory)] -->|history loaded| R
  R --> M[gpt-4.1-mini]
  M --> R
  R -->|new items saved| S
  R --> O[final_output]
```

### How it behaves

Without a session, every run is independent: ask "what did we discuss?" and the agent has no idea. With `SQLiteSession("id")`, the SDK loads the history before each run and saves the new items afterwards, so "that" in a follow-up resolves correctly. Two things are easy to miss. The default session is an in-memory SQLite database, so history dies with the process. And the whole history goes to the model on every turn, so a long conversation costs more per message than a short one.

### On AWS (design, not deployed)

A stateless agent is a function, so it fits Lambda calling Bedrock's `Converse` API. I'd keep the history outside the compute in DynamoDB, keyed by conversation ID, with a TTL for retention, or use AgentCore Memory if the customer is already on AgentCore. Instructions should be versioned like configuration, and downstream systems should parse a fixed output contract (the TRUE/FALSE prefix here) rather than free text.

## Pattern 2: tool-use loop

```mermaid
flowchart TD
  U[User input] --> M[Model]
  M -->|tool call| T{Which tool?}
  T -->|fresh facts| TV["tavily_search<br/>(runs in my process)"]
  T -->|calculation| CI["Code Interpreter<br/>(runs on OpenAI's servers)"]
  TV --> M
  CI --> M
  M -->|no tool call| O[Final answer]
```

### How it behaves

`Runner.run` calls the model, runs whatever tools it asks for, adds the results to the input and repeats until the model returns a final answer or `max_turns` stops it with `MaxTurnsExceeded`. The model decides whether to call a tool. My code only decides what the tool can do. The two tools also sit in different trust zones: `tavily_search` runs in my process with my key, while Code Interpreter runs in a sandboxed OpenAI container that expires after 20 minutes of inactivity.

The demo's `requests.post` to Tavily has no timeout or retry, and it sends the key in the JSON body. Tavily's current API reference specifies a Bearer header, so switch to that if the call returns an auth error.

### On AWS (design, not deployed)

A Bedrock Agent with an action group backed by a Lambda function is the managed version of this loop: one Lambda per integration, an IAM role per Lambda, and the agent decides when to call it. If I wanted the loop in my own code, I'd use Bedrock's tool-use support in `Converse` and run it on AgentCore Runtime or Lambda. Code execution would go to AgentCore Code Interpreter rather than a third-party sandbox, so the data stays in the account. For each tool I'd write down where it runs, which identity it uses and what data leaves the boundary, because that's what the security review will ask.

## Running it

After the setup in the [root README](../README.md), from the repo root:

```bash
python 01-OPENAI-SINGLE-AGENT/01-SIMPLE-AGENT/simple_agent.py
python 01-OPENAI-SINGLE-AGENT/02-AGENT-WITH-MEMORY/agent_with_memory.py
python 01-OPENAI-SINGLE-AGENT/03-AGENT-WITH-TOOLS/agent_with_tools.py
```

Steps 1 and 2 need `OPENAI_API_KEY`. Step 3 also needs `TAVILY_API_KEY`. The notebooks use top-level `await`, and the scripts wrap the same calls in `asyncio.run(main())`.

Tracing is on by default, and each run shows up in the [OpenAI Traces dashboard](https://platform.openai.com/traces). Set `OPENAI_AGENTS_DISABLE_TRACING=1` to turn it off.

## Tearing it down

Nothing to remove. Sessions are in memory, and Code Interpreter containers expire on their own.

## What's missing / what I'd change

| Area | Here | For real |
|---|---|---|
| Memory | In-memory `SQLiteSession` | External store with a retention policy |
| Secrets | `.env` file | AWS Secrets Manager |
| Tool calls | No timeout, no retry, no audit log | Timeouts, retries and a log of every call |
| Traces | OpenAI's dashboard by default | Decided before launch. Tracing isn't available under Zero Data Retention |
| Quality | Manual runs | An evaluation set and regression tests on prompts |

## What I learned

- An agent is a loop with an exit condition, not a single API call. `max_turns` is the control on cost and runaway behaviour, so I treat it like a timeout.
- Memory is a runtime argument, not part of the agent. Step 2 changes nothing in the `Agent` definition, only adds `session=`. That's the stateless-compute, external-session-store pattern I already use for web apps.
- Function tools and hosted tools look identical in code, but one runs in my process and the other on OpenAI's servers. That difference decides the data-classification review.
- Tracing is on by default. Where traces go is a design decision, not something to find out after the first incident.

<!-- TODO: anything that surprised you when you ran these (for example, how often the agent chose a tool when it didn't need one), and any latency or token numbers you noted. -->

## Sources

Checked on 9 December 2026.

- OpenAI Agents SDK: [Running agents](https://openai.github.io/openai-agents-python/running_agents/), [Sessions](https://openai.github.io/openai-agents-python/sessions/), [Tools](https://openai.github.io/openai-agents-python/tools/), [Tracing](https://openai.github.io/openai-agents-python/tracing/)
- OpenAI: [Code Interpreter](https://developers.openai.com/api/docs/guides/tools-code-interpreter), [Data controls](https://developers.openai.com/api/docs/guides/your-data)
- Tavily: [Search API reference](https://docs.tavily.com/documentation/api-reference/endpoint/search)

Next: [Module 02](../02-OPENAI-MULTI-AGENTS/) puts several of these agents together. [Module 06](../06-MCP-SERVERS/) serves the same kind of tool over MCP.
