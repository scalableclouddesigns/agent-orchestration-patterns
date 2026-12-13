# Lesson 18: Email triage assistant

**Files:** `workflow.json`

## What it does

Each new email is classified by an agent into **Promotion**, **Important** or **Meeting Request**, as validated
JSON. For promotions, the agent checks a preferences Google Sheet (attached as a tool) to decide relevance. A
**Switch** node routes on the category: promotions and important mail are logged to separate tabs of a triage
sheet, and meeting requests go to a second agent. That agent checks the calendar, books the slot or proposes
another time, and replies by email.

## Concepts

- **Two agents in sequence** with a deterministic **Switch** between them
- **Structured Output Parser** wrapped in an **Auto-fixing Output Parser**, which uses a second model call to
  repair invalid JSON
- A **Google Sheets tool** as a retrieval source for preferences
- **Gmail tool** (send) and Calendar tools on the second agent

## Compared with the code-first modules

This is the most "multi-agent" workflow in the module, and it maps closely to code patterns:
- **Module 02:** a code-orchestrated pipeline. Agent 1's typed output decides the route, and only one branch gets
  the powerful tools. The auto-fixing parser plays the role a retry plus Pydantic validation would.
- **LangGraph (Module 04):** a `StateGraph` with a conditional edge on `category` and one branch running a
  tool-calling agent.
- **AutoGen:** much less like it. There is no conversation between agents, only a handoff of structured data.

## Workflow

```mermaid
graph LR
    T[Gmail Trigger<br/>poll every minute] --> A1[AI Agent<br/>classify email to JSON]
    M0[OpenAI Chat Model] -. ai_languageModel .-> A1
    PREF[Google Sheets tool<br/>promotion preferences] -. ai_tool .-> A1
    SOP[Structured Output Parser] -. ai_outputParser .-> AFP[Auto-fixing Output Parser]
    M1[OpenAI Chat Model1] -. ai_languageModel .-> AFP
    AFP -. ai_outputParser .-> A1
    A1 --> SW{Switch<br/>output.category}
    SW -->|Promotion| S2[Google Sheets2<br/>append to Promotions tab]
    SW -->|Meeting Request| A2[AI Agent1<br/>schedule + reply]
    SW -->|Important| S1[Google Sheets1<br/>append to Important tab]
    M2[OpenAI Chat Model2] -. ai_languageModel .-> A2
    GC[Google Calendar<br/>get events] -. ai_tool .-> A2
    GC1[Google Calendar1<br/>create event] -. ai_tool .-> A2
    GM[Gmail<br/>send email] -. ai_tool .-> A2
```

![Canvas](ASSETS/canvas.png)

> _Screenshot placeholder: import the workflow and save a canvas screenshot as `ASSETS/canvas.png`._

## How to run

**Import.** In n8n: **Workflows → Import from File**, choose `workflow.json`. Then open each node that shows a
credential warning and select your own credential (the JSON only has placeholders such as `YOUR_OPENAI_CREDENTIAL`).

- Credentials: **OpenAI**, **Gmail OAuth2**, **Google Sheets OAuth2**, **Google Calendar OAuth2**
- Two sheets:
  - **preferences** (`YOUR_PREFERENCES_SHEET_ID`): your interests, read by the classifier
  - **triage log** (`YOUR_TRIAGE_LOG_SHEET_ID`), with tabs:
    - `Promotions`: `Promotion`, `Sender`, `Sender Email`, `reasonWhyImportant`, `isRelevant`
    - `Important`: `Sender`, `Sender Email`, `Reason`
- Select your own sheets and tabs in the three Google Sheets nodes after import
- Test with **Fetch Test Event** on the trigger before activating. The Gmail tool **sends real email**

See the [module README](../README.md#running-the-workflows) for n8n Cloud vs self-hosting.

> **Architect's note.** This is a realistic **AI-in-the-loop business process**: classify, route deterministically, then act. The
> architecture is sound because the LLM decides the category, but the **Switch** decides which tools are reachable,
> the same principle as a LangGraph conditional edge. Before production:
> - **Approval on outbound email.** The prompt says "draft reply", but the agent holds a live **send** tool. Put
>   human-in-the-loop approval on the Gmail tool, or write drafts instead.
> - **Injection boundary.** Email content flows into agents that can send mail and create events. Restrict senders,
>   and keep the action agent's input to the parsed fields only.
> - **Failure handling.** Add an error workflow and a branch for unparseable or unknown categories. The Switch has
>   no fallback output, so anything else is silently dropped.
> - **Operations.** Self-hosted, I'd run this in **queue mode** (Redis plus workers, Postgres rather than SQLite)
>   and stream logs to the SIEM (an Enterprise feature). Credentials would come from an external secrets store.

**Notes on the course code** (kept as exported):
- The second agent's prompt maps `"brandName": {{ $json.output.offerDetails }}`. It should be `brandName`.
- "Draft reply" in the prompt versus a send-capable Gmail tool, as noted above.

## Sanitization changes

Every change made to the exported JSON before publishing:

**`workflow.json`** (from the course file `7. Final_workflow.json`):

- workflow name: '7. Final_workflow' -> '18 - Email triage assistant'
- removed top-level id (instance-specific; n8n assigns a new one on import)
- removed top-level versionId (instance-specific; n8n assigns a new one on import)
- removed meta.instanceId (identifies the source n8n instance)
- removed meta.templateCredsSetupCompleted
- [Gmail Trigger] credential gmailOAuth2: id/name 'Gmail account 2' -> 'YOUR_GMAIL_CREDENTIAL' (reselect your own credential after import)
- [OpenAI Chat Model] credential openAiApi: id/name 'OpenAi account 2' -> 'YOUR_OPENAI_CREDENTIAL' (reselect your own credential after import)
- [Structured Output Parser] jsonSchemaExample: example email -> sender@example.com
- [Google Sheets] credential googleSheetsOAuth2Api: id/name 'Google Sheets account 2' -> 'YOUR_GOOGLE_SHEETS_CREDENTIAL' (reselect your own credential after import)
- [Google Sheets] documentId.value: Google Sheet URL -> https://docs.google.com/spreadsheets/d/YOUR_PREFERENCES_SHEET_ID/edit#gid=0
- [Google Sheets] sheetName.cachedResultUrl: Google Sheet URL -> https://docs.google.com/spreadsheets/d/YOUR_PREFERENCES_SHEET_ID/edit#gid=0
- [Google Sheets1] credential googleSheetsOAuth2Api: id/name 'Google Sheets account 3' -> 'YOUR_GOOGLE_SHEETS_CREDENTIAL' (reselect your own credential after import)
- [Google Sheets1] documentId.value: Google Sheet URL -> https://docs.google.com/spreadsheets/d/YOUR_TRIAGE_LOG_SHEET_ID/edit#gid=1884278218
- [Google Sheets1] sheetName.cachedResultUrl: Google Sheet URL -> https://docs.google.com/spreadsheets/d/YOUR_TRIAGE_LOG_SHEET_ID/edit#gid=1884278218
- [OpenAI Chat Model1] credential openAiApi: id/name 'OpenAi account 2' -> 'YOUR_OPENAI_CREDENTIAL' (reselect your own credential after import)
- [Google Sheets2] credential googleSheetsOAuth2Api: id/name 'Google Sheets account 3' -> 'YOUR_GOOGLE_SHEETS_CREDENTIAL' (reselect your own credential after import)
- [Google Sheets2] documentId.value: Google Sheet URL -> https://docs.google.com/spreadsheets/d/YOUR_TRIAGE_LOG_SHEET_ID/edit#gid=0
- [Google Sheets2] sheetName.cachedResultUrl: Google Sheet URL -> https://docs.google.com/spreadsheets/d/YOUR_TRIAGE_LOG_SHEET_ID/edit#gid=0
- [OpenAI Chat Model2] credential openAiApi: id/name 'OpenAi account 2' -> 'YOUR_OPENAI_CREDENTIAL' (reselect your own credential after import)
- [Google Calendar] credential googleCalendarOAuth2Api: id/name 'Google Calendar account 2' -> 'YOUR_GOOGLE_CALENDAR_CREDENTIAL' (reselect your own credential after import)
- [Google Calendar] calendar: personal Google account email -> 'primary' (the signed-in account's main calendar)
- [Google Calendar1] credential googleCalendarOAuth2Api: id/name 'Google Calendar account 2' -> 'YOUR_GOOGLE_CALENDAR_CREDENTIAL' (reselect your own credential after import)
- [Google Calendar1] calendar: personal Google account email -> 'primary' (the signed-in account's main calendar)
- [Gmail] webhookId replaced with a new random UUID (old one pointed at the source instance's webhook)
- [Gmail] credential gmailOAuth2: id/name 'Gmail account 2' -> 'YOUR_GMAIL_CREDENTIAL' (reselect your own credential after import)
