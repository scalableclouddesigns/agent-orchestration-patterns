# Module 05: a role-based crew with CrewAI, checked against a baseline

Two lessons on the same regression problem: predict weekly `Units Sold` for a supplement retailer. Lesson 19 does it by hand with pandas and scikit-learn, with no LLM. Lesson 20 hands the same job to a CrewAI crew of three agents that write and run their own Python. A workshop build. The interesting part turned out to be comparing the two.

## What it does

| Lesson | Folder | Pattern | Flow |
|---|---|---|---|
| 19 | [`19-ML-BASELINE`](19-ML-BASELINE/) | No agents: the deterministic reference | Impute, encode, time-ordered split, Linear Regression / Random Forest / XGBoost |
| 20 | [`20-DATA-SCIENCE-CREW`](20-DATA-SCIENCE-CREW/) | Prompt chaining as a role-based crew, with a code-execution tool | `planner → analyst ⇄ tool → modeler ⇄ tool` |

The dataset isn't in the repo. Put `Supplement_Sales_Weekly.csv` in `05-CREWAI/DATA/`. [`DATA/README.md`](DATA/README.md) lists the expected columns.

## Pattern 1: a deterministic baseline (lesson 19)

```mermaid
graph LR
  A[Load CSV] --> B[Median-impute<br/>Price, Discount] --> C[One-hot encode] --> D[80/20 split<br/>shuffle=False]
  D --> E[Linear Regression]
  D --> F[Random Forest]
  D --> G[XGBoost, practice]
  E & F & G --> H[Compare R², RMSE]
```

### How it behaves

It's an ordinary script. It loads 4,384 rows, imputes the 8 missing `Price` and 5 missing `Discount` values with the median, one-hot encodes `Category`, `Location` and `Platform`, and holds out the most recent 20% of weeks. My run: Linear Regression R² 0.659 / RMSE 361, Random Forest R² 0.773 / RMSE 294, XGBoost R² 0.758 / RMSE 304. `Price` and `Discount` are the top features. No API key, no cost, the same answer every time.

### On AWS (design, not deployed)

A scheduled SageMaker Processing job or AWS Batch job, with metrics written somewhere the agentic version can be scored against. It's also the fallback when the agents misbehave.

## Pattern 2: a sequential crew that writes code (lesson 20)

```mermaid
graph LR
  subgraph Crew["Crew, Process.sequential"]
    T1[Planner<br/>no tools] -->|plan as text| T2[Analyst]
    T2 -->|output as text| T3[Modeler]
  end
  T2 <-.->|writes code, reads output| X[["Notebook Code Executor<br/>exec() + pip install"]]
  T3 <-.-> X
  X <--> G[("Python globals<br/>shared_df, X_train, trained_model")]
```

### How it behaves

Each agent has a role, a goal and a backstory, and owns one task with an `expected_output`. `Process.sequential` runs the tasks in list order and gives each one the earlier outputs as text. No agent can delegate, so the order is fixed, and the only loops are each agent retrying its own tool calls, up to `max_iter` (default 25). Every tool call is another LLM call, so the script prints `token_usage` after each crew.

The agents don't have the analysis code. They write it, run it with the custom `NotebookCodeExecutor` tool, read the output or traceback and try again. The tool runs the code with `exec()` in the script's own global namespace, which is how `X_train` and `trained_model` pass between agents: through hidden Python state, not the LLM context. It can also `pip install` any package the model names.

The course's task specs don't match the data. The preprocessing task only encodes `Platform` and never imputes the missing values. In the instructor's run, the modeler hit a `ValueError` on the string columns, encoded `Category` and `Location` itself, and trained without imputation (recent scikit-learn Random Forests accept missing values). It worked around the flawed spec instead of reporting it. The instructor's run reported Random Forest R² 0.781. My baseline gives 0.773 on the same split. The numbers are close, but they come from different preprocessing, and without lesson 19 I'd have had no way to know that.

I ran both crews offline with a scripted stand-in LLM to check the wiring (tool calls, shared globals, log output). I haven't run them against the OpenAI API.

### On AWS (design, not deployed)

The tool decides whether this is production-ready, not the agents. I'd run agent-written code in AgentCore Code Interpreter, or a Fargate task per run with no outbound network, read-only data from S3 and a time limit. I'd bake an approved image instead of allowing `pip install` at run time, pass explicit references (S3 keys, `output_pydantic` results) between tasks instead of globals, and save the generated code, its output and the token usage as run artifacts. Then I'd score every run against the baseline before anyone trusts the numbers. CrewAI can use Bedrock models through its `LLM` class.

## Running it

This module needs its own virtual environment and Python 3.12 or 3.13. `crewai` 1.15.52 needs `openai>=2.30,<3`, which clashes with `openai-agents==0.2.2`. Create the venv with `python -m venv` so it includes `pip`, because the code tool calls `python -m pip`.

```bash
python -m venv .venv-crewai
# Windows: .venv-crewai\Scripts\activate    macOS/Linux: source .venv-crewai/bin/activate
pip install -r 05-CREWAI/requirements.txt

python 05-CREWAI/19-ML-BASELINE/ml_baseline.py                 # no API key; add --no-plots for metrics only
python 05-CREWAI/20-DATA-SCIENCE-CREW/data_science_crew.py     # tool test, course crew, Decision Tree vs RF crew
python 05-CREWAI/20-DATA-SCIENCE-CREW/data_science_crew.py --base-only   # tool test and course crew only
```

Lesson 20 needs `OPENAI_API_KEY`. Before running it, remember it executes LLM-written code on your machine: use the dedicated venv, a dataset you're happy to expose, and ideally a container. CrewAI sends anonymous telemetry by default. Set `CREWAI_DISABLE_TELEMETRY=true` to turn it off, and `CREWAI_TRACING_ENABLED=false` to skip the first-run trace prompt.

## Tearing it down

Delete `crew_log.txt` in the lesson folder if you don't want to keep the agents' full output (it's git-ignored). If the agents installed packages, they're in `.venv-crewai`, so deleting the venv removes them.

## What broke along the way

CrewAI changed a lot between the course (0.118.0) and 1.15.52. The course passed a LangChain `ChatOpenAI` object as the LLM, which 1.x rejects with a validation error, so it's now `LLM(model="gpt-6-luna")` (the course's `gpt-4.1-mini-2025-04-14` shuts down on 14 January 2027). In Jupyter, `kickoff()` raises `RuntimeError` inside the running event loop, so the notebook uses `await kickoff_async()`. CrewAI has also deprecated its own `allow_code_execution` option and now points to sandbox services (E2B, Modal), which says a lot about the risk of the course's `exec()` tool.

Smaller things: lesson 19's "75/25" practice actually uses 70/30, and the "shuffle" practice changes the agent's goal but not the task description, so it never shuffles.

## What's missing / what I'd change

No sandbox, no structured output between tasks, no task guardrails, no `human_input`, and no hierarchical process. The crew is defined in Python rather than CrewAI's YAML layout (`config/agents.yaml`, `config/tasks.yaml`), which would let non-engineers review the roles and prompts. I'd fix the task spec so the agents impute and encode like the baseline, then compare again.

## What I learned

- Before handing an analysis to agents, keep a deterministic version with a known answer. It becomes the evaluation for the agentic one.
- CrewAI reads like a staffing plan (roles, goals, tasks with expected outputs), but the risk sits in the tool. Agents that write and `exec()` code need a sandbox.
- A crew that quietly works around a flawed task spec still needs checking against the baseline. A plausible R² told me nothing about whether the agents did what I asked.
- The real state was in Python globals, invisible to the LLM context and to the logs. If a run fails halfway, there's nothing to inspect or resume. Explicit state is worth the extra code.

<!-- TODO: if you ran the crew against the real API: how many LLM calls and tokens per run (token_usage), how long it took, and what R² the agents got versus the 0.773 baseline. When would you suggest a crew to a customer, and when not? -->

## Sources

Checked on 11 December 2026.

- CrewAI docs: [LLM connections](https://docs.crewai.com/en/learn/llm-connections), [Telemetry](https://docs.crewai.com/en/telemetry.md), [Code Interpreter tool](https://docs.crewai.com/en/tools/ai-ml/codeinterpretertool) (removed; `allow_code_execution` deprecated)
- PyPI: [crewai](https://pypi.org/project/crewai/)
- OpenAI [deprecations](https://developers.openai.com/api/docs/deprecations)
