# Lesson 17: Gmail-triggered calendar agent

**Files:** `workflow.json`

## What it does

The lesson 16 agent now runs on a **Gmail Trigger** that polls the inbox every minute instead of on a chat
message. The prompt includes the sender and the email snippet, so an email such as "Are you available at 8 PM?
If so, book ..." results in a calendar check and a booking without anyone opening a chat.

## Concepts

- **Polling trigger** (`gmailTrigger`, every minute): the workflow becomes event-driven
- Mapping trigger fields (`From`, `snippet`) into the prompt
- The same tools as lesson 16, now invoked autonomously

## Compared with the code-first modules

None of the code modules had an event trigger: each was started by a script or a notebook cell. In code
this needs a scheduler or webhook receiver plus the agent: a cron job or a cloud function calling `Runner.run`, or a
LangGraph run started by a queue consumer. n8n provides the trigger, polling state and retries as configuration.

## Workflow

```mermaid
graph LR
    T[Gmail Trigger<br/>poll every minute] --> A[AI Agent<br/>Calendar assistant prompt<br/>From + snippet + now]
    M[OpenAI Chat Model<br/>gpt-6-luna] -. ai_languageModel .-> A
    G1[Google Calendar<br/>Get many events] -. ai_tool .-> A
    G2[Google Calendar1<br/>Create event] -. ai_tool .-> A
```

![Canvas](ASSETS/canvas.png)

> _Screenshot placeholder: import the workflow and save a canvas screenshot as `ASSETS/canvas.png`._

## How to run

**Import.** In n8n: **Workflows → Import from File**, choose `workflow.json`. Then open each node that shows a
credential warning and select your own credential (the JSON only has placeholders such as `YOUR_OPENAI_CREDENTIAL`).

- Credentials: **OpenAI**, **Gmail OAuth2**, **Google Calendar OAuth2**
- Use **Fetch Test Event** on the trigger to test with the latest email, then publish/activate to run on every poll
- n8n 3.0 note: Gmail Trigger versions 1–1.3 now run with version 1.4 behaviour (at most 10 emails per poll by
  default, drafts and sent mail skipped)

See the [module README](../README.md#running-the-workflows) for n8n Cloud vs self-hosting.

> **Architect's note.** **Prompt injection becomes the main risk.** Anyone who can email this inbox can put instructions in front of
> an agent that has write access to the calendar. Before production I would:
> - filter senders (an allow-list or domain check before the agent)
> - separate classification from action, as lesson 18 starts to do
> - require approval for writes
> - send all runs to an audit log
> 
> Polling every minute is also a quota and cost decision: each email is at least one LLM call.

**Change from the course:** `gpt-4.5-preview` → `gpt-6-luna`, as in lesson 16.

## Sanitization changes

Every change made to the exported JSON before publishing:

**`workflow.json`** (from the course file `6. Adding_Email_Trigger.json`):

- workflow name: '5. Adding_Email_Trigger' -> '17 - Gmail-triggered calendar agent'
- removed top-level id (instance-specific; n8n assigns a new one on import)
- removed top-level versionId (instance-specific; n8n assigns a new one on import)
- removed meta.instanceId (identifies the source n8n instance)
- removed meta.templateCredsSetupCompleted
- [OpenAI Chat Model] credential openAiApi: id/name 'OpenAi account' -> 'YOUR_OPENAI_CREDENTIAL' (reselect your own credential after import)
- [OpenAI Chat Model] model gpt-4.5-preview -> gpt-6-luna (gpt-4.5-preview shut down 14 Jul 2025; its listed replacement gpt-4.1 shuts down 14 Jan 2027, replacement gpt-6-luna)
- [Google Calendar] credential googleCalendarOAuth2Api: id/name 'Google Calendar account' -> 'YOUR_GOOGLE_CALENDAR_CREDENTIAL' (reselect your own credential after import)
- [Google Calendar] calendar: personal Google account email -> 'primary' (the signed-in account's main calendar)
- [Google Calendar1] credential googleCalendarOAuth2Api: id/name 'Google Calendar account' -> 'YOUR_GOOGLE_CALENDAR_CREDENTIAL' (reselect your own credential after import)
- [Google Calendar1] calendar: personal Google account email -> 'primary' (the signed-in account's main calendar)
- [Gmail Trigger] credential gmailOAuth2: id/name 'Gmail account' -> 'YOUR_GMAIL_CREDENTIAL' (reselect your own credential after import)
