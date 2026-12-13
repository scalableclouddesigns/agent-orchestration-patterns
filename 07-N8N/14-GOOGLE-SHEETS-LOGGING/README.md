# Lesson 14: Log summaries to Google Sheets

**Files:** `workflow.json`

## What it does

Lesson 12's summarizer gains a regular (non-AI) **Google Sheets** node after the agent. It appends the
original input and the summary as a new row, so every run leaves a record in a spreadsheet.

## Concepts

- Mixing **AI nodes** with standard **integration nodes** in one workflow
- **Expressions** that reach back to an earlier node: `{{ $('When chat message received').item.json.chatInput }}`
- **Google OAuth2 credential** and the "Append row" operation with mapped columns

## Compared with the code-first modules

In the code modules this step would be a Python function or a deterministic node after the model call: a
LangGraph edge from the agent to a "save" node, or a step after `Runner.run` returns. n8n's advantage is the
integration catalogue: the Sheets call is a configured node, not client code and OAuth handling.

## Workflow

```mermaid
graph LR
    T[When chat message received] --> A[AI Agent<br/>Summarize in one sentence]
    M[OpenAI Chat Model] -. ai_languageModel .-> A
    A --> GS[Google Sheets<br/>Append row: Input, Summary]
```

![Canvas](ASSETS/canvas.png)

> _Screenshot placeholder: import the workflow and save a canvas screenshot as `ASSETS/canvas.png`._

## How to run

**Import.** In n8n: **Workflows → Import from File**, choose `workflow.json`. Then open each node that shows a
credential warning and select your own credential (the JSON only has placeholders such as `YOUR_OPENAI_CREDENTIAL`).

- Credentials: **OpenAI** and **Google Sheets OAuth2**. On n8n Cloud you can sign in with Google. Self-hosted
  instances need their own OAuth client from Google Cloud Console
- Create a sheet with columns `Input` and `Summary`, then select it in the Google Sheets node (it replaces
  `YOUR_SUMMARIES_SHEET_ID`)

See the [module README](../README.md#running-the-workflows) for n8n Cloud vs self-hosting.

> **Architect's note.** Writing AI output into a system of record is where governance starts. Define which identity writes (a
> service account, not a personal Google login), what data is allowed to leave for the LLM, and how long the
> logged inputs are kept. In an enterprise the same node would point at a CRM, an ITSM ticket or a data warehouse.
> n8n's integration catalogue is the main reason to choose it for that last mile.

## Sanitization changes

Every change made to the exported JSON before publishing:

**`workflow.json`** (from the course file `3. Google_Sheet_Integration.json`):

- workflow name: 'Demo: My first AI Agent in n8n' -> '14 - Log summaries to Google Sheets'
- removed top-level id (instance-specific; n8n assigns a new one on import)
- removed top-level versionId (instance-specific; n8n assigns a new one on import)
- removed meta.instanceId (identifies the source n8n instance)
- removed meta.templateCredsSetupCompleted
- [When chat message received] webhookId replaced with a new random UUID (old one pointed at the source instance's webhook)
- [OpenAI Chat Model] credential openAiApi: id/name 'OpenAi account' -> 'YOUR_OPENAI_CREDENTIAL' (reselect your own credential after import)
- [Google Sheets] credential googleSheetsOAuth2Api: id/name 'Google Sheets account' -> 'YOUR_GOOGLE_SHEETS_CREDENTIAL' (reselect your own credential after import)
- [Google Sheets] documentId.value: Google Sheet URL -> https://docs.google.com/spreadsheets/d/YOUR_SUMMARIES_SHEET_ID/edit
- [Google Sheets] sheetName.cachedResultUrl: Google Sheet URL -> https://docs.google.com/spreadsheets/d/YOUR_SUMMARIES_SHEET_ID/edit#gid=0
