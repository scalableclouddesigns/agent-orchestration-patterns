# Module 03: conversational agents with AutoGen

A small AI marketing team built with the AutoGen 0.2 API (`ag2==0.14.0`). Two agents brainstorm a campaign, then the same team runs across OpenAI, Gemini and Claude, then they join a group chat with me in the loop. A workshop build to see how "agents talking to each other" behaves compared with the run loop in Modules 01 and 02.

## What it does

| Lesson | Folder | Adds | Agents |
|---|---|---|---|
| 6 | [`06-TWO-AGENT-CHAT`](06-TWO-AGENT-CHAT/) | `ConversableAgent`, `initiate_chat`, `max_turns` | CMO and Brand Marketer on `gpt-4o-mini` |
| 7 | [`07-MULTI-MODEL-AGENTS`](07-MULTI-MODEL-AGENTS/) | One `llm_config` per agent | CMO on Gemini, Brand Marketer on OpenAI, Social Media Strategist on Claude (practice) |
| 8 | [`08-GROUP-CHAT-HUMAN-IN-THE-LOOP`](08-GROUP-CHAT-HUMAN-IN-THE-LOOP/) | `UserProxyAgent`, `GroupChat`, `GroupChatManager` | Me, CMO, Brand Marketer, Social Media Strategist (practice) |

The task throughout is a campaign for a sustainable shoe brand. No agent runs code (`code_execution_config=False`), so Docker isn't needed.

## Pattern 1: two-agent conversation (lessons 6 and 7)

```mermaid
sequenceDiagram
  participant CMO as CMO (Gemini in lesson 7)
  participant BM as Brand Marketer (OpenAI)
  CMO->>BM: initial task
  loop until max_turns = 4
    BM-->>CMO: campaign ideas
    CMO-->>BM: feedback
  end
  Note over CMO,BM: chat_history holds the transcript
```

### How it behaves

There's no run loop and no final output. The CMO starts a chat, the two agents reply to each other in turn, and the conversation ends when `max_turns` runs out. The CMO's prompt asks it to reach a final answer in 2 or 3 turns, but nothing enforces that. Only the turn limit stops the chat. Each reply is generated from the whole conversation so far, so tokens grow with every turn.

Switching an agent to another provider is one line of config (`api_type: "google"` or `"anthropic"`), which is the appeal of lesson 7. The cost is that each provider brings its own keys, terms, rate limits and deprecation schedule. Two of the course's models had already been shut down when I ran it, and `ag2` 0.14.0 rejected the course's `temperature = 1.6` (the maximum is 1.0).

### On AWS (design, not deployed)

The useful shape here is generate-and-review: a drafter and a reviewer with a hard round limit. I'd build that as a Step Functions loop with two Bedrock calls and a counter, and an explicit "approved" field in the reviewer's output as the exit condition. Bedrock also helps with the multi-provider problem, because Anthropic, Meta, Mistral and Amazon models sit behind one API, one set of IAM permissions and one bill. That's far easier to govern than three vendor keys in a `.env` file.

## Pattern 2: group chat with a human in the loop (lesson 8)

```mermaid
flowchart TD
  H(["Me<br/>UserProxyAgent, human_input_mode = ALWAYS"])
  M{{"GroupChatManager<br/>an LLM picks the next speaker"}}
  M -- "opens with 'Hello team!!'" --> H
  H --> M
  M <--> C[CMO, Gemini]
  M <--> B[Brand Marketer, OpenAI]
  M -. practice .- S[Social Media Strategist, Claude]
  M --> E(["Ends when I type exit,<br/>or max_round is reached (20, practice 10)"])
```

### How it behaves

A `GroupChatManager` reads the shared transcript each round and asks its own LLM who should speak next. So every round is two model calls: one to choose the speaker and one for the speaker's reply. I'm just another participant: the manager opens by sending "Hello team!!" to me, and my first reply sets the task. The chat ends when I type `exit`, `quit` or `terminate`, or when `max_round` is hit.

Course quirks I noted: the group chat uses the lesson 6 Brand Marketer rather than the one lesson 7 had just reset (same config, so no visible effect), and the practice run sets both `max_round=10` and `max_turns=10`.

### On AWS (design, not deployed)

I wouldn't put an LLM-selected group chat in a production workflow. The human-in-the-loop part does translate, though: it becomes an approval step. A Step Functions task with `waitForTaskToken` pauses the run, a person approves in Slack, Teams or a ticket, and the run resumes. That needs durable state between steps, which a terminal prompt doesn't have. If code execution were ever switched on, it would go to AgentCore Code Interpreter or an isolated container with no credentials, never the host.

## Running it

This module needs its own virtual environment: `ag2[openai]==0.14.0` needs `openai>=2.44`, and `openai-agents==0.2.2` in the root environment needs `openai<2`.

```bash
python -m venv .venv-autogen
# Windows: .venv-autogen\Scripts\activate    macOS/Linux: source .venv-autogen/bin/activate
pip install -r 03-AUTOGEN/requirements.txt

python 03-AUTOGEN/06-TWO-AGENT-CHAT/two_agent_chat.py
python 03-AUTOGEN/07-MULTI-MODEL-AGENTS/multi_model_agents.py
python 03-AUTOGEN/08-GROUP-CHAT-HUMAN-IN-THE-LOOP/group_chat_human_in_the_loop.py   # interactive
```

Lesson 6 needs `OPENAI_API_KEY`. Lessons 7 and 8 also need `GOOGLE_API_KEY`, plus `ANTHROPIC_API_KEY` for the Claude practice agent. Lesson 8 waits for input in the terminal. Type `exit` to end each chat.

## Tearing it down

Nothing to remove.

## What broke along the way

"AutoGen" is now several different packages. The course installed `pyautogen` unpinned, which today installs a proxy for `autogen-agentchat` with no `autogen` module at all. Microsoft archived its AutoGen repository on 20 November 2026 and points new users to Microsoft Agent Framework. AG2 1.x dropped the `autogen` package. The only place the 0.2-style API still lives is `ag2` 0.14.0, so every dependency in this module is pinned.

Models changed too: `gemini-2.0-flash` (shut down 1 June 2026) became `gemini-3.6-flash`, and `claude-3-5-sonnet-20240620` (retired 28 October 2025) became `claude-sonnet-5-5`. `gpt-4o-mini` still works but is listed for shutdown on 14 January 2027.

## What's missing / what I'd change

No termination signal in lessons 6 and 7, only turn limits. No observability beyond `chat_history`. And no evaluation of whether the Gemini CMO is actually better than an OpenAI one. The course suggests some models suit some roles, which I'd treat as a hypothesis to test, not a design rule.

## What I learned

- AutoGen treats collaboration as a conversation rather than a run loop. Agents take turns, and `max_turns` is the real budget control.
- A different provider per agent is a single config line, but every provider adds its own keys, terms and deprecation schedule. Two of the course's models had been retired by the time I ran it.
- In a group chat, a manager LLM picks the next speaker each round. The human is just another participant, and round limits and termination messages decide when the chat ends.
- LLM speaker selection doubles the calls per round. For anything cost-sensitive I'd fix the speaking order.
- I wouldn't start new production work on the 0.2 API. Its lineage is split, and I'd evaluate Microsoft Agent Framework or AG2 1.x on their own terms.

<!-- TODO: did the group chat ramble, loop, or pick odd speakers? Did max_turns or max_round actually cut a chat off mid-thought? Did the Gemini CMO behave noticeably differently from the OpenAI one? -->

## Sources

Checked on 10 December 2026.

- Microsoft AutoGen [repository](https://github.com/microsoft/autogen) (archived), [`pyautogen` on PyPI](https://pypi.org/project/pyautogen/)
- AutoGen 0.2 docs: [conversation patterns](https://microsoft.github.io/autogen/0.2/docs/tutorial/conversation-patterns)
- AG2 docs: [Google Gemini](https://docs.ag2.ai/latest/docs/user-guide/models/google-gemini/), [Anthropic](https://docs.ag2.ai/latest/docs/user-guide/models/anthropic/), [human in the loop](https://docs.ag2.ai/latest/docs/user-guide/basic-concepts/human-in-the-loop/), [code execution](https://docs.ag2.ai/latest/docs/user-guide/advanced-concepts/code-execution/)
- Model deprecations: [Google](https://ai.google.dev/gemini-api/docs/deprecations), [Anthropic](https://docs.anthropic.com/en/docs/about-claude/model-deprecations), [OpenAI](https://platform.openai.com/docs/deprecations)
