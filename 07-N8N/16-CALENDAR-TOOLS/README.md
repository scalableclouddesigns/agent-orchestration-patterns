# Lesson 16: Agent with Google Calendar tools

**Files:** `workflow.json`

## What it does

A chat agent gets two **Google Calendar tool** nodes: one lists events, one creates an event. The model
fills in the tool parameters (time range, start, end, title) through `$fromAI()`, so requests like "book a meeting
from 5 to 6 PM titled ..." become calendar writes. The current time is injected with `{{ $now }}`.

## Concepts

- **App nodes as tools** (`googleCalendarTool`): any supported node can be attached on the `ai_tool` port
- **`$fromAI()`**: the model supplies a parameter value at run time, with a manual tool description
- Injecting context into the prompt (`{{ $now }}`)

## Compared with the code-first modules

These are function tools (`@function_tool`, `@tool`) without writing the function. `$fromAI('Start')`
corresponds to a typed argument in a tool signature. Unlike Module 01, the tool has **write** access to a real
system. None of the code modules had a tool with side effects like this.

## Workflow

```mermaid
graph LR
    T[When chat message received] --> A[AI Agent<br/>Calendar assistant prompt + now]
    M[OpenAI Chat Model<br/>gpt-6-luna] -. ai_languageModel .-> A
    G1[Google Calendar<br/>Get many events] -. ai_tool .-> A
    G2[Google Calendar1<br/>Create event] -. ai_tool .-> A
```

![Canvas](ASSETS/canvas.png)

> _Screenshot placeholder: import the workflow and save a canvas screenshot as `ASSETS/canvas.png`._

## How to run

**Import.** In n8n: **Workflows → Import from File**, choose `workflow.json`. Then open each node that shows a
credential warning and select your own credential (the JSON only has placeholders such as `YOUR_OPENAI_CREDENTIAL`).

- Credentials: **OpenAI**, **Google Calendar OAuth2**
- The calendar is set to `primary` (the signed-in account's main calendar). Pick another one in both Calendar
  nodes if needed
- Try "What meetings do I have today?", then "Book a meeting from 5 to 6 PM titled ..." 

See the [module README](../README.md#running-the-workflows) for n8n Cloud vs self-hosting.

> **Architect's note.** The first tool with **side effects** changes the risk profile. Give the credential the narrowest OAuth scope
> and a dedicated calendar, not an executive's primary one. Log every write, and consider n8n's human-in-the-loop
> option for tools, which requires approval before an AI Agent executes a specific tool. Reads can be autonomous;
> writes need a policy.

**Change from the course:** `gpt-4.5-preview` was shut down on 14 Jul 2025. OpenAI lists `gpt-4.1` as its
replacement, but `gpt-4.1` is itself scheduled for shutdown on 14 Jan 2027 with `gpt-6-luna` as the replacement,
so this lesson uses `gpt-6-luna`.

## Sanitization changes

Every change made to the exported JSON before publishing:

**`workflow.json`** (from the course file `5. Adding_tools_calendar.json`):

- workflow name: '4. Adding_tools_calendar' -> '16 - Agent with Google Calendar tools'
- removed top-level id (instance-specific; n8n assigns a new one on import)
- removed top-level versionId (instance-specific; n8n assigns a new one on import)
- removed meta.instanceId (identifies the source n8n instance)
- removed meta.templateCredsSetupCompleted
- [When chat message received] webhookId replaced with a new random UUID (old one pointed at the source instance's webhook)
- [OpenAI Chat Model] credential openAiApi: id/name 'OpenAi account' -> 'YOUR_OPENAI_CREDENTIAL' (reselect your own credential after import)
- [OpenAI Chat Model] model gpt-4.5-preview -> gpt-6-luna (gpt-4.5-preview shut down 14 Jul 2025; its listed replacement gpt-4.1 shuts down 14 Jan 2027, replacement gpt-6-luna)
- [Google Calendar] credential googleCalendarOAuth2Api: id/name 'Google Calendar account' -> 'YOUR_GOOGLE_CALENDAR_CREDENTIAL' (reselect your own credential after import)
- [Google Calendar] calendar: personal Google account email -> 'primary' (the signed-in account's main calendar)
- [Google Calendar1] credential googleCalendarOAuth2Api: id/name 'Google Calendar account' -> 'YOUR_GOOGLE_CALENDAR_CREDENTIAL' (reselect your own credential after import)
- [Google Calendar1] calendar: personal Google account email -> 'primary' (the signed-in account's main calendar)
