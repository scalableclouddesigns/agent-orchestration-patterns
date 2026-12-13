# Lesson 13: Agent with memory and web search

**Files:** `workflow.json` (course, n8n 2.x), `workflow-n8n3.json` (variant for n8n 3.x)

## What it does

Built from an n8n template: an AI Agent with **Simple Memory** (a conversation window) and a **SerpAPI**
Google-search tool. The agent decides when to search, and remembers earlier turns in the same chat session,
for example a follow-up such as "What about Michelin-star ones?".

## Concepts

- **Memory sub-node** (`memoryBufferWindow`, "Simple Memory") on the `ai_memory` port, keyed by the chat session
- **Tool sub-node** on the `ai_tool` port. The agent chooses when to call it
- Starting from an **n8n template**
- No prompt defined: the agent takes the chat input directly

## Compared with the code-first modules

Memory here does what `SQLiteSession` did in Module 01, and what a LangGraph checkpointer does per
`thread_id`. The search tool is the same pattern as Module 01's and lesson 10's Tavily tool. The agent loop
(model → tool → model) is hidden inside the AI Agent node, as it is inside `Runner.run`.

## Workflow

```mermaid
graph LR
    T[When chat message received] --> A[AI Agent]
    M[OpenAI Chat Model<br/>gpt-4o-mini] -. ai_languageModel .-> A
    MEM[Simple Memory] -. ai_memory .-> A
    S[SerpAPI tool] -. ai_tool .-> A
```

![Canvas](ASSETS/canvas.png)

> _Screenshot placeholder: import the workflow and save a canvas screenshot as `ASSETS/canvas.png`._

## How to run

**Import.** In n8n: **Workflows → Import from File**, choose `workflow.json`. Then open each node that shows a
credential warning and select your own credential (the JSON only has placeholders such as `YOUR_OPENAI_CREDENTIAL`).

- Credentials: **OpenAI**, plus a SerpApi key ([serpapi.com](https://serpapi.com))
- **n8n 2.x:** import `workflow.json` and create a **SerpAPI** credential
- **n8n 3.x:** import `workflow-n8n3.json`. n8n 3.0 removed the *SerpApi (Google Search)* node, so this variant
  calls the SerpApi REST API with the **HTTP Request** node as a tool, which is n8n's documented replacement path.
  Create a **Query Auth** credential with name `api_key` and your SerpApi key as the value

See the [module README](../README.md#running-the-workflows) for n8n Cloud vs self-hosting.

> **Architect's note.** - **Memory placement.** n8n's docs warn not to use Simple Memory in **queue mode**, because calls may land on
>   different workers. A scaled deployment needs an external memory store (a database or Redis-backed memory
>   node). This is the same "state outside the compute" decision as Modules 01 and 04.
> - **Vendor-node risk.** A built-in integration node was deprecated in 2.35 and removed in 3.0. Low-code
>   platforms carry the same dependency risk as code libraries. Pin the n8n version, and read the breaking-changes
>   page before every upgrade.

## Sanitization changes

Every change made to the exported JSON before publishing:

**`workflow.json`** (from the course file `2. AI_agent_memory_searchAPI.json`):

- workflow name: '2. AI_agent_memory_searchAPI' -> '13 - Agent with memory and web search'
- removed top-level id (instance-specific; n8n assigns a new one on import)
- removed top-level versionId (instance-specific; n8n assigns a new one on import)
- removed meta.instanceId (identifies the source n8n instance)
- removed meta.templateCredsSetupCompleted
- [When chat message received] webhookId replaced with a new random UUID (old one pointed at the source instance's webhook)
- [OpenAI Chat Model] credential openAiApi: id/name 'OpenAi account' -> 'YOUR_OPENAI_CREDENTIAL' (reselect your own credential after import)
- [SerpAPI] credential serpApi: id/name 'SerpAPI account' -> 'YOUR_SERPAPI_CREDENTIAL' (reselect your own credential after import)

**`workflow-n8n3.json`** (added for this repo): same as `workflow.json`, but the removed *SerpApi (Google Search)* node is replaced by an **HTTP Request** tool node (`GET https://serpapi.com/search`, `engine=google`, `q` from `$fromAI('query')`) with a `YOUR_SERPAPI_QUERY_AUTH_CREDENTIAL` placeholder.
