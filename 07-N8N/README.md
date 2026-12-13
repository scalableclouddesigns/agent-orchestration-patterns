# Module 07: low-code agent workflows with n8n

Seven n8n workflows that build up to an email triage assistant: a chat agent, then memory and search, Google Sheets logging, structured output, calendar tools, a Gmail trigger, and finally a classifier that routes each email to a different branch. A learning build on n8n Cloud, the first non-code tool in the repo. Each lesson folder has a sanitised `workflow.json` to import and its own README.

## What it does

| Lesson | Folder | Adds |
|---|---|---|
| 12 | [`12-CHAT-SUMMARIZATION-AGENT`](12-CHAT-SUMMARIZATION-AGENT/) | Chat Trigger, AI Agent node, OpenAI model (Claude in `practice-solution-translate-claude.json`) |
| 13 | [`13-AGENT-MEMORY-WEB-SEARCH`](13-AGENT-MEMORY-WEB-SEARCH/) | Simple Memory, SerpApi search tool |
| 14 | [`14-GOOGLE-SHEETS-LOGGING`](14-GOOGLE-SHEETS-LOGGING/) | Google Sheets write after the agent |
| 15 | [`15-STRUCTURED-OUTPUT`](15-STRUCTURED-OUTPUT/) | Structured Output Parser |
| 16 | [`16-CALENDAR-TOOLS`](16-CALENDAR-TOOLS/) | Google Calendar nodes as tools, `$fromAI()` arguments |
| 17 | [`17-GMAIL-TRIGGER`](17-GMAIL-TRIGGER/) | Gmail Trigger: the agent runs on every new email |
| 18 | [`18-EMAIL-TRIAGE-ASSISTANT`](18-EMAIL-TRIAGE-ASSISTANT/) | Two agents, Switch routing, auto-fixing parser, Gmail send tool |

## Pattern 1: event-triggered agent with structured output (lessons 14 to 17)

```mermaid
graph LR
  T[Chat or Gmail trigger] --> A[AI Agent]
  M[OpenAI model] -. model .-> A
  P[Structured Output Parser] -. parser .-> A
  C[Calendar tools] -. tools .-> A
  A --> S[Google Sheets]
```

### How it behaves

The AI Agent node is a root node with sub-nodes plugged in: a model, optional memory, tools and an output parser. Swapping OpenAI for Claude is a sub-node change. Any app node can become a tool, with its arguments filled in by the model through `$fromAI()`. The Structured Output Parser is the contract between the agent and the deterministic nodes after it, the low-code version of `output_type` in Module 02.

Two things change the risk. Lesson 16 gives the agent a calendar tool that can create events, the first tool in the repo with side effects. Lesson 17 makes it event-driven: every new email starts a run, so anyone who can email the inbox can put text in front of an agent with write tools. That's prompt injection with a very low barrier.

### On AWS (design, not deployed)

SES receipt rules (or an EventBridge rule for other event sources) start a Lambda function or a Step Functions execution, which calls Bedrock with a JSON schema for the output and writes to DynamoDB or the system of record. Bedrock Guardrails can screen the incoming email text for prompt attacks before the model sees it. I'd keep write tools behind an approval step, at least until there's a track record.

## Pattern 2: routing (lesson 18)

```mermaid
graph LR
  T[Gmail Trigger] --> A1[Classifier agent<br/>JSON + auto-fixing parser<br/>preferences Sheet as a tool]
  A1 --> SW{Switch on category}
  SW -->|Promotion| P[Sheets: Promotions tab]
  SW -->|Important| I[Sheets: Important tab]
  SW -->|Meeting Request| A2[Scheduler agent<br/>Calendar + Gmail send tools]
```

### How it behaves

The first agent classifies each email as Promotion, Important or Meeting Request, as validated JSON. For promotions it checks a preferences sheet, attached as a tool. If the JSON comes back malformed, the Auto-fixing Output Parser makes a second model call to repair it. Then a plain Switch node routes on the category. Only the meeting-request branch reaches the second agent, which can read the calendar, create events and send email.

This is the part I'd copy into any design: the LLM classifies, but deterministic logic decides which tools are reachable. A misclassified promotion ends up in the wrong sheet tab. It can't send an email.

### On AWS (design, not deployed)

A Step Functions workflow: one Bedrock call that returns the category as JSON (validated in the state machine, with a retry instead of a fix-up call), then a `Choice` state. The meeting branch calls a Bedrock Agent, or a second Bedrock call with tool use, whose Lambda tools hold the calendar and email permissions. The other branches never get those permissions. I'd send replies through a `waitForTaskToken` approval at first.

## Running it

The course workflows came from n8n Cloud. To run them on your own instance:

1. Import: Workflows, then Import from File, then choose the lesson's `workflow.json`. For lesson 13 on n8n 3.x, use `workflow-n8n3.json` instead.
2. Create credentials and select them on every node that shows a warning. The JSON only has placeholders such as `YOUR_OPENAI_CREDENTIAL`.
3. Point the Google Sheets nodes at your own sheets where they reference `YOUR_*_SHEET_ID`. Calendars default to `primary`.
4. Test before activating: use Open chat for the chat lessons, and Fetch Test Event on the Gmail trigger. Lesson 18's Gmail tool sends real email.

| Credential | Lessons |
|---|---|
| OpenAI | 12 to 18 |
| Anthropic | 12 (practice file) |
| SerpAPI, or Query Auth for the 3.x variant | 13 |
| Google Sheets OAuth2 | 14, 15, 18 |
| Google Calendar OAuth2 | 16, 17, 18 |
| Gmail OAuth2 | 17, 18 |

On n8n Cloud, Google credentials can use n8n's managed OAuth. Self-hosted instances need their own OAuth client in Google Cloud Console and a backed-up `N8N_ENCRYPTION_KEY` (commented out in `.env.example`). The workflows don't read the repo's `.env`.

## Tearing it down

Deactivate the workflows, especially 17 and 18. The Gmail trigger polls every minute, and lesson 18's agent sends real email and creates calendar events. Then delete the n8n credentials and revoke n8n's access in your Google account's third-party connections.

## What broke along the way

The exports needed cleaning before they could go in a public repo. They contained the instructor's personal Google account email as the Calendar ID (12 times), three real Google Sheet URLs, credential names and IDs, and webhook IDs tied to the source instance. Each lesson README lists every change.

Models had moved on: `gpt-4.5-preview` (shut down 14 July 2025) is now `gpt-6-luna`, and `claude-3-7-sonnet-20250219` (retired 19 February 2026) is now `claude-sonnet-5-5`. n8n 3.0 removed the SerpApi node that lesson 13 uses, so `workflow-n8n3.json` calls SerpApi through an HTTP Request tool instead, and Gmail Trigger versions 1 to 1.3 now behave like 1.4.

The version picture was confusing. n8n's release notes list 3.5.6, but npm's `latest` tag is 2.50.9 with no 3.x release. All 9 workflow files import into a local n8n 2.50.9, and every node type and version they use is in its catalogue. I haven't run them with live credentials.

## What's missing / what I'd change

No human approval before the calendar or email tools act, and n8n has that built in. No canvas screenshots yet (each `ASSETS/` folder is a placeholder). Simple Memory isn't safe in queue mode, so a scaled instance would need Postgres or Redis memory. Version control of workflow JSON is noisy, and git-based source control is a paid feature.

## When I'd pick n8n over code

n8n gets to a working integration fastest: Gmail, Sheets and Calendar each took one node. The code-first frameworks win on testing, control and portability. The risk with n8n isn't capability, it's governance drift: personal credentials, unreviewed workflows sending company data to LLMs, and no promotion path from test to production. The combination I'd suggest is n8n for triggers and connectors, calling a code-first agent behind an internal API for the reasoning-heavy step, or exposing vetted n8n workflows to code agents through n8n's MCP Server Trigger.

## What I learned

- In n8n, an agent is a root node with a model sub-node, so swapping OpenAI for Claude is a configuration change rather than a code change.
- Simple Memory is fine on one instance but unsafe in queue mode, and a built-in vendor node can be removed in a major release, just like a library API.
- The integration catalogue is n8n's real advantage. Writing to a system of record is one node, and that's also where data governance starts.
- An output parser is the contract between a probabilistic step and deterministic systems.
- Any app node can become a tool with `$fromAI()` arguments, and the first tool with write access changes the risk profile.
- Event-driven agents are easy to build and easy to attack, because anyone who can email the inbox can put text in front of an agent with write tools.
- Let the LLM classify, but let a deterministic Switch decide which tools are reachable. It's the same pattern as a LangGraph conditional edge.

<!-- TODO: did you see mis-routed emails in lesson 18, and did the auto-fixing parser ever have to repair output? Any pain points with credentials or imports? -->

## Sources

Checked on 11 December 2026.

- n8n docs: [Release notes](https://docs.n8n.io/release-notes/), [v3.0 breaking changes](https://docs.n8n.io/changelog/v30-breaking-changes.md), [Export and import](https://docs.n8n.io/workflows/export-import/), [Google credentials](https://docs.n8n.io/integrations/builtin/credentials/google/), [Simple Memory](https://docs.n8n.io/integrations/builtin/cluster-nodes/sub-nodes/n8n-nodes-langchain.memorybufferwindow/), [Human-in-the-loop for tools](https://docs.n8n.io/build/integrate-ai/ai-examples/human-in-the-loop-for-tools.md), [MCP servers](https://docs.n8n.io/build/integrate-ai/mcp-servers.md), [Queue mode](https://docs.n8n.io/deploy/host-n8n/configure-n8n/scaling/enable-queue-mode.md), [Source control](https://docs.n8n.io/administer/use-source-control-and-environments/understand-source-control.md)
- n8n [LICENSE.md](https://github.com/n8n-io/n8n/blob/master/LICENSE.md)
- Model deprecations: [OpenAI](https://developers.openai.com/api/docs/deprecations), [Anthropic](https://platform.claude.com/docs/en/about-claude/model-deprecations)
