# Module 02: multi-agent patterns with the OpenAI Agents SDK

Two lessons that go from one agent to several working together, using `openai-agents==0.2.2`. Lesson 4 chains agents in plain Python. Lesson 5 lets the model coordinate: one agent calls others as tools, another hands off control, and an input guardrail sits in front. A learning build, mainly so I could see the difference between orchestrating in code and orchestrating with the model.

## What it does

| Lesson | Folder | Patterns | Agents |
|---|---|---|---|
| 4 | [`04-MULTI-AGENT-WORKFLOWS`](04-MULTI-AGENT-WORKFLOWS/) | Prompt chaining in code | Researcher, Analyst, Writer. Also Creative Director, Strategist, Copywriter |
| 5 | [`05-GUARDRAILS-AND-HANDOFFS`](05-GUARDRAILS-AND-HANDOFFS/) | Input guardrail, agents as tools, handoff | Guardrail check, Planner, Searcher, FundamentalsAnalyst, SentimentAnalyst, Writer |

Lesson 4 turns a research question into an executive report. Lesson 5 produces an investment report on a stock, and blocks the request if it's political.

## Pattern 1: prompt chaining in code (lesson 4)

```mermaid
flowchart LR
  Q([User query]) --> M["manager_run()<br/>plain Python"]
  M -->|1| R[Researcher<br/>+ tavily_search]
  R -->|AnalysisSummary| M
  M -->|2| A[Analyst]
  A -->|AnalysisSummary| M
  M -->|3| W[Writer]
  W -->|FinalReport| O([Report])
```

### How it behaves

The order is fixed in `manager_run()`, and each agent returns a Pydantic object (`output_type`) that the code hands to the next one. That makes it predictable: cost and latency are roughly the sum of three agent runs, and each step can be tested or retried on its own. The catch is context. All three agents share one `SQLiteSession`, so the Writer re-reads the whole earlier conversation as well as the summaries passed to it explicitly. Every later step pays for everything before it.

Two quirks in the course code, which I left as written: the Writer's instructions mention helper tools it doesn't have, and `tavily_search` has no docstring here, so the model gets an empty tool description.

### On AWS (design, not deployed)

This is a Step Functions state machine where each state calls Bedrock, or a Bedrock Flow if the customer wants it visual. Each step gets its own model (a small one for summarising, a larger one for the report), its own retry policy and a JSON schema for its output. I'd pass only what each step needs in the state payload rather than a shared transcript, which keeps the token bill flat.

## Pattern 2: guardrail, agents as tools and handoff (lesson 5)

```mermaid
flowchart TD
  U([User query]) --> G{{"Input guardrail<br/>classifier agent"}}
  G -- political --> X[InputGuardrailTripwireTriggered<br/>run stops]
  G -- passes --> P[Planner<br/>SearchPlan]
  P -- "handoff: transfer_to_writer" --> W[Writer<br/>FinalReport]
  W -- as_tool --> S[Searcher]
  W -- as_tool --> F[FundamentalsAnalyst]
  W -. "as_tool (practice)" .-> SA[SentimentAnalyst]
```

### How it behaves

The guardrail is a separate classifier agent. If it decides the request is political, the SDK raises `InputGuardrailTripwireTriggered` and the run stops. The script catches it and prints "Blocked by input guardrail". In the current SDK, input guardrails run in parallel with the agent by default, so the main model may already have started (and cost money) before the tripwire fires.

Agents as tools and handoffs look similar but behave differently:

| | Handoff (Planner to Writer) | Agent as tool (Writer to Searcher) |
|---|---|---|
| Who's in control afterwards | The receiving agent takes over | The caller stays in charge and gets a result back |
| What the model sees | A tool called `transfer_to_<agent>` | A tool with the name and description you give it |
| History | The full previous history, unless an `input_filter` trims it | Only what `custom_output_extractor` returns |

One request fans out a long way: a guardrail call, the Planner, the Writer and up to three specialists, each with its own searches. The traces dashboard shows it as a tree, and that's where I'd look before picking models.

Course bugs I left in place and noted: the Planner is told to call `handoff_to_writer`, but the tool is registered as `transfer_to_writer`. The defence-guardrail practice builds a new planner and then runs the old one, so the guardrail never fires. And the guardrail agents have no `model`, so they fall back to the SDK 0.2.2 default, `gpt-4o`, even though the file defines `small_model = "gpt-4.1-nano"` for that job.

### On AWS (design, not deployed)

Bedrock Guardrails covers the input check with denied topics, and `ApplyGuardrail` can run it as a standalone call before any agent starts, which avoids the parallel-spend problem. The Writer with specialist tools maps to Bedrock Agents multi-agent collaboration in supervisor mode. The Planner-to-Writer handoff is closer to "supervisor with routing", where the supervisor passes the request straight to one collaborator. If the history holds PII, I'd filter what moves between agents rather than pass the whole transcript.

## Running it

After the setup in the [root README](../README.md), from the repo root:

```bash
python 02-OPENAI-MULTI-AGENTS/04-MULTI-AGENT-WORKFLOWS/multi_agent_workflows.py
python 02-OPENAI-MULTI-AGENTS/05-GUARDRAILS-AND-HANDOFFS/guardrails_and_handoffs.py
```

Both need `OPENAI_API_KEY` and `TAVILY_API_KEY`. Each script runs every demo in its notebook, practice solutions included, so a full run makes a lot of model and search calls. Lesson 5 writes three long reports.

## Tearing it down

Nothing to remove.

## When I'd pick which

| Choose | When | Cost and latency |
|---|---|---|
| One agent with tools ([Module 01](../01-OPENAI-SINGLE-AGENT/)) | One role with a few integrations | Lowest: one loop, one context |
| Agents chained in code (lesson 4) | The steps are known in advance and need different prompts, models or schemas | Predictable: about the sum of the steps |
| Agents coordinated by the model (lesson 5) | The route depends on the request | Varies with what the model decides to call |

I split into more agents only when one agent's prompt or tool list gets too broad to behave reliably, and I put policy in a guardrail rather than a prompt, because the model can ignore an instruction but it can't skip a guardrail.

## What I learned

- Chaining agents in code, with typed Pydantic outputs as the contract between them, gives a predictable pipeline. The catch is that every agent pays for the context it is given.
- A handoff transfers control of the conversation, while agents as tools keep one orchestrator in charge. Guardrails are separate model calls that stop a run by raising an exception.
- A guardrail that runs in parallel protects the output but not the bill. If blocking the spend matters, it has to run first.
- Instructions and wiring drift apart silently. Two of the course's bugs (the wrong handoff tool name and the unused defence guardrail) didn't raise any error. The traces were the only place they showed.

<!-- TODO: did the politics guardrail ever block something it shouldn't have, or miss something? Roughly how many model calls and how long one lesson 5 report took (from the traces)? When would you steer a customer away from model-driven orchestration? -->

## Sources

Checked on 10 December 2026. Features in the current docs, such as the blocking guardrail option, may need a newer SDK than 0.2.2.

- OpenAI Agents SDK: [Agent orchestration](https://openai.github.io/openai-agents-python/multi_agent/), [Guardrails](https://openai.github.io/openai-agents-python/guardrails/), [Handoffs](https://openai.github.io/openai-agents-python/handoffs/), [Tools](https://openai.github.io/openai-agents-python/tools/)
- `openai-agents` v0.2.2 source, [`openai_provider.py`](https://github.com/openai/openai-agents-python/blob/v0.2.2/src/agents/models/openai_provider.py): `DEFAULT_MODEL = "gpt-4o"`
