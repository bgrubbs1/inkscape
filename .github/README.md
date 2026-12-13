# Inkscape browser editor

[Open Inkscape](https://bgrubbs1.github.io/inkscape/native/) · [Verified tests](../native/verification/browser-status.json) · [Build and source](../BROWSER-NATIVE.md)

The real Inkscape 1.4.4 interface runs on your device as WebAssembly. The separate personal Copilot extension can inspect the document, see its actual canvas, apply approved native actions, create editable SVG drawings, and save or reopen projects. No desktop installation or remote application stream is required.

```mermaid
flowchart LR
  U[Your prompt] --> C[Official personal Copilot]
  C -->|Approved tool| E[VS Code browser extension]
  E -->|Origin-checked messages| B[Connected Inkscape panel]
  B --> W[Inkscape and GTK WebAssembly on your device]
  W -->|Actual pixels and SVG metadata| C
  W --> P[SVG projects in browser storage]
```

Tested in the official personal VS Code browser editor: import a public JPEG, move it from X=20 to X=100, reopen the saved SVG and restore X=20; create and view an editable valve drawing from a prompt; save both projects and reopen them after a full browser reload with matching SHA-256 fingerprints. [Test details](../native/verification/browser-status.json).

Usage: install `vscode-extension/inkscape-browser-editor-0.1.0.vsix` in a supported official VS Code browser client, run **Inkscape: Open Browser Editor**, then choose **Connect Copilot**. Start a new chat after connecting. Copilot uses its own account and normal tool confirmations; this repository contains no AI credentials.

| Folder | Modify here |
| --- | --- |
| `native/` | Native interface, runtime and browser message bridge |
| `vscode-extension/` | Copilot tools, approvals and panel integration |
| `.github/copilot-instructions.md` | Repository instructions for Copilot |
| `native/samples/` | Attributed public test input |
| `native/verification/` | Build and browser test receipts |
| `tools/` | Pinned source build and browser integration scripts |

This is an experimental browser port. Python extensions, PDF import, printing and desktop integrations are excluded upstream. Projects are stored in this browser profile and do not sync across devices; keep exported backups. Tested operations do not establish complete desktop feature parity or phone support. GIMP and Blender remain independent repositories.
