# Lesson 15: Structured output to Google Sheets

**Files:** `workflow.json`

## What it does

The agent now returns JSON with a `Tag` and a `Summary`. The OpenAI model is set to JSON response format,
and a **Structured Output Parser** sub-node validates the shape. The Sheets node maps `output.Tag` and
`output.Summary` to separate columns.

## Concepts

- **Output parser sub-node** (`outputParserStructured`) on the `ai_outputParser` port, defined by a JSON example
- "Require specific output format" on the agent (`hasOutputParser`)
- Model option `responseFormat: json_object`

## Compared with the code-first modules

This is Module 02's `output_type` (a Pydantic model as the contract between agents) and LangGraph's typed
state, expressed as a JSON example instead of a class. The schema is looser: an example rather than a typed model.
But the purpose is the same: downstream nodes depend on fields, not free text.

## Workflow

```mermaid
graph LR
    T[When chat message received] --> A[AI Agent<br/>Summarize + tag as JSON]
    M[OpenAI Chat Model<br/>response format: JSON] -. ai_languageModel .-> A
    P[Structured Output Parser<br/>Tag, Summary] -. ai_outputParser .-> A
    A --> GS[Google Sheets<br/>Append row: Input, Summary, Tag]
```

![Canvas](ASSETS/canvas.png)

> _Screenshot placeholder: import the workflow and save a canvas screenshot as `ASSETS/canvas.png`._

## How to run

**Import.** In n8n: **Workflows → Import from File**, choose `workflow.json`. Then open each node that shows a
credential warning and select your own credential (the JSON only has placeholders such as `YOUR_OPENAI_CREDENTIAL`).

- Credentials: **OpenAI**, **Google Sheets OAuth2**
- Add a `Tag` column to the lesson 14 sheet and select it in the Google Sheets node

See the [module README](../README.md#running-the-workflows) for n8n Cloud vs self-hosting.

> **Architect's note.** Structured output is the integration contract between a probabilistic step and deterministic systems. Treat
> the schema like an API contract: version it, validate it, and decide what happens on failure (retry, auto-fix as
> in lesson 18, or route to a dead-letter sheet or queue). Never let malformed output reach a system of record silently.

## Sanitization changes

Every change made to the exported JSON before publishing:

**`workflow.json`** (from the course file `4. Parsed_strctured_output.json`):

- workflow name: '3. Parsed_strctured_output' -> '15 - Structured output to Google Sheets'
- removed top-level id (instance-specific; n8n assigns a new one on import)
- removed top-level versionId (instance-specific; n8n assigns a new one on import)
- removed meta.instanceId (identifies the source n8n instance)
- removed meta.templateCredsSetupCompleted
- [When chat message received] webhookId replaced with a new random UUID (old one pointed at the source instance's webhook)
- [OpenAI Chat Model] credential openAiApi: id/name 'OpenAi account' -> 'YOUR_OPENAI_CREDENTIAL' (reselect your own credential after import)
- [Google Sheets] credential googleSheetsOAuth2Api: id/name 'Google Sheets account' -> 'YOUR_GOOGLE_SHEETS_CREDENTIAL' (reselect your own credential after import)
- [Google Sheets] documentId.value: Google Sheet URL -> https://docs.google.com/spreadsheets/d/YOUR_SUMMARIES_SHEET_ID/edit
- [Google Sheets] sheetName.cachedResultUrl: Google Sheet URL -> https://docs.google.com/spreadsheets/d/YOUR_SUMMARIES_SHEET_ID/edit#gid=0
