# Lesson 12: Chat summarization agent

**Files:** `workflow.json`, `practice-solution-translate-claude.json`

## What it does

A chat trigger passes each message to an **AI Agent** node that summarizes it in one sentence using
`gpt-4o-mini`. It is the n8n version of lesson 09's first graph, built on the canvas instead of in code. The
practice solution swaps the chat model sub-node for Anthropic Claude and asks for a French translation.

## Concepts

- **Chat Trigger** (`chatTrigger`), which gives the workflow a built-in chat window for testing. It can also be made publicly available
- **AI Agent** root node with a *defined* prompt that references `{{ $json.chatInput }}`
- **Chat model sub-node** connected on the `ai_languageModel` port. Swapping providers is a sub-node swap, as the Claude practice file shows

## Compared with the code-first modules

This is Module 01's `Agent` plus `Runner.run`, or lesson 09's one-node `StateGraph`. The prompt template
plays the role of `instructions`, and the model sub-node plays the role of `model=`. In AutoGen terms it is a single
`ConversableAgent` reply. The difference is that the run loop, the chat UI and the hosting are all provided by n8n.

## Workflow

```mermaid
graph LR
    T[When chat message received] --> A[AI Agent<br/>Summarize in one sentence]
    M[OpenAI Chat Model<br/>gpt-4o-mini] -. ai_languageModel .-> A
```

![Canvas](ASSETS/canvas.png)

> _Screenshot placeholder: import the workflow and save a canvas screenshot as `ASSETS/canvas.png`._

## How to run

**Import.** In n8n: **Workflows → Import from File**, choose `workflow.json`. Then open each node that shows a
credential warning and select your own credential (the JSON only has placeholders such as `YOUR_OPENAI_CREDENTIAL`).

- Credentials: **OpenAI** (and **Anthropic** for the practice file)
- Open the workflow and click **Open chat**, then paste a paragraph to summarize

See the [module README](../README.md#running-the-workflows) for n8n Cloud vs self-hosting.

> **Architect's note.** Single-prompt flows like this are where low-code tools shine for **citizen developers**: a business team
> can wire an LLM step into a process in minutes. The architect's job is the guardrails around that speed. Use
> organization-owned credentials, not personal keys, and an approved list of model providers. Decide who may
> make a chat trigger public, because a public chat URL is an internet-facing endpoint that spends your tokens.

## Sanitization changes

Every change made to the exported JSON before publishing:

**`workflow.json`** (from the course file `1. Basic_Summarization_Agent.json`):

- workflow name: '1. Basic_Summarization_Agent' -> '12 - Chat summarization agent'
- removed top-level id (instance-specific; n8n assigns a new one on import)
- removed top-level versionId (instance-specific; n8n assigns a new one on import)
- removed meta.instanceId (identifies the source n8n instance)
- removed meta.templateCredsSetupCompleted
- [When chat message received] webhookId replaced with a new random UUID (old one pointed at the source instance's webhook)
- [OpenAI Chat Model] credential openAiApi: id/name 'OpenAi account' -> 'YOUR_OPENAI_CREDENTIAL' (reselect your own credential after import)

**`practice-solution-translate-claude.json`** (from the course file `Practice_Opportunity_Solution_1.json`):

- workflow name: 'Practice Opportunity Solution 1' -> '12 - Practice solution: translate to French with Claude'
- removed top-level id (instance-specific; n8n assigns a new one on import)
- removed top-level versionId (instance-specific; n8n assigns a new one on import)
- removed meta.instanceId (identifies the source n8n instance)
- removed meta.templateCredsSetupCompleted
- [When chat message received] webhookId replaced with a new random UUID (old one pointed at the source instance's webhook)
- [Anthropic Chat Model] credential anthropicApi: id/name 'Anthropic account' -> 'YOUR_ANTHROPIC_CREDENTIAL' (reselect your own credential after import)
- [Anthropic Chat Model] model claude-3-7-sonnet-20250219 -> claude-sonnet-5-5 (claude-3-7-sonnet-20250219 retired 19 Feb 2026; Anthropic lists claude-sonnet-5-5)
