# Inkscape tools and connections

The existing MCP server ID is `creative-inkscape`. Copilot uses a stdio client, a private Unix socket and the pinned server in the native app container.

| Setting | Source of truth |
|---|---|
| VS Code MCP server command | [.vscode/mcp.json](../../.vscode/mcp.json) |
| Workspace-root MCP configuration for compatible clients | [.mcp.json](../../.mcp.json) |
| Private transport | [tools/site_mcp/bridge.py](../../tools/site_mcp/bridge.py) |
| App-specific server selection | [tools/site_mcp/launch.py](../../tools/site_mcp/launch.py) |
| Pinned upstream integration and license | [tools/upstream/UPSTREAM.json](../../tools/upstream/UPSTREAM.json) |
| Native runtime, mounts, CPU/memory limits and GUI streaming | [.devcontainer/browser/compose.yaml](../../.devcontainer/browser/compose.yaml) |
| Official extensions, chat defaults and forwarded GUI port | [.devcontainer/browser/devcontainer.json](../../.devcontainer/browser/devcontainer.json) |

Keep these as the canonical settings; this folder documents them instead of introducing duplicate configuration. The native Blender add-on or GIMP plug-in connects through runtime loopback. Inkscape uses saved SVG files and its native CLI. Each repository starts only its matching app integration.

An agent skill teaches a workflow; it does not install a native plug-in or add an MCP tool. A VS Code extension adds client behavior. An MCP server exposes callable operations. Add another integration only for a defined missing capability, after checking its publisher, permissions, data flow and entitlement.

Copilot model calls are cloud-hosted. Private app ports do not make AI inference local. Normal tool approvals remain separate from instructions, and separately enabled terminal/file tools can have broader workspace access. Restart a server after changing its configuration; rebuild/reinstall the runtime when its image or overlay requires it. Verify a small native edit and read back the saved result.
