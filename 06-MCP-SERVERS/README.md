# Module 06: tools over MCP

Both ends of a Model Context Protocol connection. Lesson 21 is a Gradio app that publishes four AI-tutor functions as MCP tools. Lesson 22 is an OpenAI Agents SDK agent with no tools of its own that finds and calls them over the protocol. A learning build. Every earlier module rewrote its tools for its own framework, and I wanted to see what changes when a tool becomes a service.

## What it does

| Lesson | Folder | Role | Transport |
|---|---|---|---|
| 21 | [`21-GRADIO-MCP-SERVER`](21-GRADIO-MCP-SERVER/) | Server: `explain_concept`, `summarize_text`, `generate_flashcards`, `quiz_me` (plus `explain_concept_in_language` with `--practice`) | Streamable HTTP and legacy HTTP+SSE |
| 22 | [`22-MCP-AGENT-CLIENT`](22-MCP-AGENT-CLIENT/) | Client: `Agent(mcp_servers=[...])`, discovery with `list_tools()`, multi-turn history | HTTP+SSE as in the course, `--streamable-http` for the current transport |

[`HOST-CONFIGS/`](HOST-CONFIGS/) has sanitised examples for registering the lesson 21 server in Claude Desktop (through `mcp-remote`) and in URL-based hosts like Cursor. That part isn't from the course.

## Pattern: tools served over MCP and discovered at run time

```mermaid
sequenceDiagram
  participant A as Agent (Runner)
  participant C as MCP client
  participant S as MCP server (Gradio)
  participant O as OpenAI API
  A->>C: connect()
  C->>S: initialize
  A->>C: list_tools()
  C->>S: tools/list
  S-->>C: 4 tools + JSON schemas
  A->>O: model call with the MCP tools
  O-->>A: tool call: explain_concept
  A->>C: call_tool
  C->>S: tools/call
  S->>O: LLM call inside the tool
  S-->>A: tool result
  A->>O: model call with the result
  O-->>A: final answer
```

### How it behaves

On the server side, `launch(mcp_server=True)` turns each Gradio event handler into an MCP tool. The name comes from the function, the input schema from the type hints and UI defaults, and the description from the docstring. The generated schema isn't always what the code says: `level` is typed `int`, but it's published as a `number` with a default of 3, taken from the UI slider. Worth checking what actually goes out.

On the client side, the agent's code knows nothing but a URL. On each run the SDK asks the server for its tool list and offers those tools to the model as ordinary function tools. Start the server with `--practice` and a fifth tool appears, and the agent can call it with no client change. History stays in the client (`result.to_input_list()`). The server keeps none.

Each tool call costs three model calls: the agent choosing the tool, the LLM call inside the tool, and the agent's final answer. And the server has no authentication, so anyone who can reach port 7860 spends my OpenAI credits. That's why it binds to `127.0.0.1`, not the course's `0.0.0.0`.

In the instructor's run, the agent called `explain_concept` for "how iPhone works", then `quiz_me` on the iPhone for a follow-up that never mentioned the iPhone, so the topic came from the carried history. I checked both lessons offline, with OpenAI stubbed on the server and a scripted stand-in model in the client, over both transports. I haven't run it against the OpenAI API.

### On AWS (design, not deployed)

AgentCore Gateway is the managed version of the server side. It can turn existing Lambda functions and OpenAPI-described APIs into MCP tools, with inbound auth through AgentCore Identity or Cognito. If the customer wants to run their own server, I'd put it in a container on ECS Fargate behind an ALB or API Gateway, with Streamable HTTP, OAuth tokens scoped per tool, and the server's own credentials in Secrets Manager with least privilege. Either way, the client side needs a server allowlist, deliberate timeouts, a log of every `tools/call` with the caller's identity, and tool descriptions reviewed like code, because they go straight into the model's context.

## When I'd use MCP

| | Framework tools (`@function_tool`, `@tool`, `BaseTool`, n8n tool nodes) | MCP server |
|---|---|---|
| Reuse | Re-wrapped for each framework | One server for any MCP host |
| Discovery | Fixed when the agent is built | Asked for at run time |
| Where it runs | Your process, your identity | The server's process, with its own credentials |
| Overhead | Low | A service to deploy, secure, version and keep up |
| Failure modes | In-process errors | Network, sessions, timeouts |

My rule of thumb: start with framework tools, and move a tool to an MCP server when a second consumer appears, or when it needs its own credentials, owner or release cycle. That's the same point at which I'd turn a library function into a service.

## Running it

Module 06 uses the root environment: `gradio[mcp]==6.33.0` resolves alongside `openai-agents==0.2.2`. Both lessons need `OPENAI_API_KEY`.

```bash
# terminal 1: the server (leave it running)
python 06-MCP-SERVERS/21-GRADIO-MCP-SERVER/tutor_mcp_server.py              # course server
python 06-MCP-SERVERS/21-GRADIO-MCP-SERVER/tutor_mcp_server.py --practice   # + fifth tool

# terminal 2: the agent
python 06-MCP-SERVERS/22-MCP-AGENT-CLIENT/mcp_agent_client.py                    # all demos, HTTP+SSE
python 06-MCP-SERVERS/22-MCP-AGENT-CLIENT/mcp_agent_client.py --streamable-http  # current transport
python 06-MCP-SERVERS/22-MCP-AGENT-CLIENT/mcp_agent_client.py --chat             # interactive loop
```

To test the server without spending agent tokens, use MCP Inspector (needs Node.js):

```bash
npx @modelcontextprotocol/inspector
# transport "Streamable HTTP", URL http://127.0.0.1:7860/gradio_api/mcp/, then List Tools
```

Gradio sends usage analytics by default. Set `GRADIO_ANALYTICS_ENABLED=False` to turn them off.

## Tearing it down

Stop the server with Ctrl+C. If you registered it in a desktop host with `HOST-CONFIGS/`, remove that entry too, or the host will keep trying to connect.

## What broke along the way

The course put the client's 60-second session timeout inside the `MCPServerSse` params dict, which only reads `url`, `headers`, `timeout` and `sse_read_timeout`. It was silently ignored, so every tool call ran with the 5-second default, short enough for a slow streaming LLM tool to fail now and then. It's now passed as `client_session_timeout_seconds=60`.

The course also describes MCP wrongly. It talks about a `/mcp/manifest.json` and an `/mcp/action` endpoint, but MCP is JSON-RPC over a transport, with `tools/list` and `tools/call`. The `/gradio_api/mcp/schema` URL it fetches is a Gradio convenience, not part of the protocol. And it uses HTTP+SSE, which the MCP spec replaced with Streamable HTTP in the 2025-03-26 revision. The agent's instructions also hard-code the tool list and tell the model to write tool-call JSON by hand, neither of which the SDK needs.

`gpt-4o-mini` (listed for shutdown on 14 January 2027) is now `gpt-6-luna` on both sides.

## What's missing / what I'd change

No authentication, no stdio server, no standalone `FastMCP` server, no resources or prompts (only tools), and no gateway. I'd also turn on `cache_tools_list=True` for a stable server, because the SDK otherwise calls `tools/list` on every run.

## What I learned

- An MCP tool's schema is generated from code, and its docstring goes straight into the model's context. So the description belongs in the security review, and I'd review it like code.
- The agent's code only knows a URL. Tools are discovered at run time, so the server can change without a client release. Timeouts, auth and allowlists move to the client and gateway side.
- Function calling doesn't change with MCP. The model still sees JSON-schema tools. MCP only standardises how the host gets those tools and runs the calls.
- A config value that's silently ignored is worse than an error. The 5-second timeout would have shown up as intermittent failures, not a crash.

<!-- TODO: any trouble with the transports, timeouts or MCP Inspector when you ran it? Did you register it in Claude Desktop or Cursor, and how did that go? -->

## Sources

Checked on 11 December 2026.

- MCP specification: [Transports](https://modelcontextprotocol.io/specification/latest/basic/transports), [2025-03-26 Transports](https://modelcontextprotocol.io/specification/2025-03-26/basic/transports)
- MCP docs: [Inspector](https://modelcontextprotocol.io/docs/tools/inspector.md)
- Gradio: [Building an MCP server with Gradio](https://www.gradio.app/guides/building-mcp-server-with-gradio)
- PyPI: [gradio](https://pypi.org/project/gradio/), [openai-agents](https://pypi.org/project/openai-agents/), [mcp](https://pypi.org/project/mcp/)
- OpenAI [deprecations](https://developers.openai.com/api/docs/deprecations)
