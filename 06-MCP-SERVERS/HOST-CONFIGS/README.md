# Example host configs (not from the course)

The course connects to the lesson 21 server only from Python (lesson 22). These sanitized examples
register the same server in desktop MCP hosts. They contain no keys, paths or user names. Start the
lesson 21 server first, and keep it on `127.0.0.1`.

| File | Host | How it connects |
| --- | --- | --- |
| [`claude_desktop_config.example.json`](claude_desktop_config.example.json) | Claude Desktop | Claude Desktop launches local servers over stdio, so `mcp-remote` (Node.js, run with `npx`) bridges stdio to the server's Streamable HTTP endpoint |
| [`mcp.example.json`](mcp.example.json) | Clients that accept a server URL directly, such as Cursor | Streamable HTTP at `/gradio_api/mcp/`. Other hosts use a different file name and top-level key; check your host's docs |

**Claude Desktop:** Settings → Developer → Edit Config, merge the `ai-tutor` entry into
`mcpServers`, then quit and reopen Claude Desktop. Needs Node.js for `npx`.

**If a server needs a token,** don't paste it into the JSON. Hosts that support environment
variables or a secret store should supply it at run time, and the file you commit keeps a placeholder.

Both formats follow Gradio's [MCP server guide](https://www.gradio.app/guides/building-mcp-server-with-gradio).
