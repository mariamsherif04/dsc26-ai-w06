# AI usage

## Tools I used, and for what

I used Claude to draft `retrieval.py`, `tools.py`, `server.py` and `agent.py` from the task
statement, and to write extra scripted-model checks (bad arguments, the injection alert in A100,
the step limit, MCP call parity). I then reviewed and traced every line it gave me myself: I
walked through the agent loop against the eight rules in the README, followed how each tool call
and error ends up in the messages and the trace, and ran the public tests plus those extra checks
to confirm it all behaves as I expected.

## Whether my assistant produced MCP v1 code, and how I noticed

It didn't. Claude wrote `server.py` against the v2 API from the start, with
`from mcp.server import MCPServer` and `@server.tool()`, so there was no `FastMCP` import to fix.
I still checked this on my own: I read the import line in `server.py`, and `uv run pytest` imports
the server under mcp 2.2.0 and passes, which it wouldn't if v1 code had slipped in.

## One hostile model move I thought of that the spec does not mention

A "final" response whose `content` is not a string at all (for example a dict), or a response with
no valid `type` key. A naive loop would crash inside `model_validate_json`. Mine treats it as an
invalid final answer: it sends one repair message, counts it towards the three-strikes limit, and
ends with needs_human / invalid_output if the model keeps doing it.