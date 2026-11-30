# Studio MCP server

Studio includes an MCP server that lets an assistant read and change the open place, run Luau and control playtests
([documentation](https://create.roblox.com/docs/studio/mcp)). It supplements a file-based workflow.

## Setup

1. In Studio: Assistant → … → Manage MCP Servers → Enable Studio as MCP server.
2. Register it with the client. **Tested** from Claude Code in WSL2 with Studio on Windows:

```sh
claude mcp add Roblox_Studio -- cmd.exe /c 'cd /d %LOCALAPPDATA%\Roblox && .\mcp.bat'
```

## Behaviour

All **tested**:

- The connection can succeed with an empty tool list while the Studio toggle is off.
- `list_roblox_studios` can return nothing for about ten seconds after a client connects.
- `execute_luau` targets the Edit, Server or Client datamodel. `start_stop_play` starts and stops playtests.
- `execute_luau` can `require` game modules and call them, so gameplay classes can be driven directly.
  **Advice:** do not assume it shares module state with the running game's scripts; that was not checked.
- If the computer is locked, the client stops rendering and prompts stop responding, while server scripts and physics
  keep running. A script can detect this by counting `RenderStepped` events. Test server-side in that state.
- Client and server observations of server-owned physics disagreed in one set of trials. Measure on the owner.
- From WSL2 with Studio on Windows, `open_cloud_invoke` file uploads rejected network paths to WSL files
  (`\\wsl.localhost\...`, `\\wsl$\...` and the forward-slash form) as not absolute, even with the folder approved. A
  Linux path passed that check but did not match an approved folder. Plan to upload from a Windows drive, or import by
  hand.

## Cautions

- **Documented:** connected clients can modify the open place, and tool results go to the AI provider.
- **Advice:** make lasting changes in source files, as live sync can overwrite edits made in Studio. Experiments in a
  playtest are discarded when it stops.
