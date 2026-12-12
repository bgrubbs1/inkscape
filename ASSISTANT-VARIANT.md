# Inkscape with GitHub Copilot

Usage: open this branch in the browser Dev Container, sign in to the official Copilot client, and review the MCP server before starting it.

This branch enables AI features and recommends the official GitHub Copilot extensions. It retains the native app image, application files and existing MCP bridge from `web-app`. It does not enable automatic tool approval or select a premium model. A valid Copilot entitlement and organization policy are separate requirements.

## Personal test

1. Create an isolated test checkout or Codespace from `web-copilot`; choose the browser Dev Container. Existing sessions do not change branch or rebuild automatically. Check your included allocation first; stop at its limit.
2. Open the native editor on Private port 3000 and create a new synthetic document.
3. In VS Code, finish official Copilot sign-in, trust this workspace after reviewing it, and use **MCP: List Servers** to start `creative-inkscape`. The workspace's `.vscode/mcp.json` uses the container's private socket.
4. Ask Copilot to inspect the app, make a small test edit, save a new native project and reopen it. Approve only the intended tools. Verify the document in the app; a tool list alone does not establish successful editing.

When using desktop VS Code directly on a Docker host, review `.vscode/mcp.local.example.json` and merge this app's entry into your local client configuration instead. The container socket is not a Windows path. The included root `.mcp.json` supports the official Copilot CLI from the repository root.

## Verified personal setup

The official client was tested under the personal `bgrubbs1` GitHub identity, with one-time approval for the native tool call. See `ASSISTANT-VALIDATION.json` for the exact workflow and limits. No company account or service is configured.

The profile defaults new workspaces to maximized Chat so the compact app window has room for its input. Existing saved layouts may require **Maximize Secondary Side Bar** once from the Chat title bar; this layout was visually checked in the compact browser window. Restore the same control when you want the code editor. See the [official setting documentation](https://code.visualstudio.com/updates/v1_103#_open-chat-as-maximized).
