<p align="center"><img src="../site/cover.svg" alt="Inkscape Web — independent browser editor" width="100%"></p>

# Inkscape Web

The full Inkscape interface, available in a private browser session. Create vector artwork, refine paths and work with editable SVG documents in the native editor.

**[Open Inkscape](https://legendary-carnival-vjj7vjx545phwv7x-3000.app.github.dev/)** · **[Start / resume session](https://github.com/codespaces/legendary-carnival-vjj7vjx545phwv7x)** · **[Web home](https://bgrubbs1.github.io/inkscape/)**

Normal editing does not require Copilot or an AI subscription. This repository is an independent browser deployment of [Inkscape](https://gitlab.com/inkscape/inkscape), with the original upstream source and licenses preserved.

## Quick start

1. If the app session is stopped, choose **Start / resume session** and sign in to GitHub. Wait for the workspace to connect.
2. Choose **Open Inkscape** to open the full application GUI in a separate browser tab.
3. Work through the native File, editing and export menus. Save projects before stopping the session.

The web index opens the actual native app directly. Use [connection help](https://bgrubbs1.github.io/inkscape/start.html) to resume a stopped session. A small Copilot control in the native client opens the connected assistant workspace in a separate compact window; the full application menus stay native.

## Native browser workflow

| Item | Configuration |
| --- | --- |
| Native runtime | Inkscape 1.4.2 in a pinned Linux container |
| Editable project | `.svg` |
| Project folder | `/workspace/.browser-projects/` |
| Browser access | GitHub-authenticated, Private port 3000 |
| Normal-use branch | `web-app` |
| AI | Optional; disabled in the normal workspace UI by default |

Native path union, saved SVG reopening, fill changes and verified PNG export. The native workflow was verified on December 12, 2026. See the [test record](../site-validation.json) for the evidence and limits. Verification covers the recorded workflows, not every upstream feature or every client/network combination.

## Files and backups

Use the native File menu to save projects and export SVG, PNG and the formats supported by the installed Inkscape build. The browser session toolbar’s **Files** panel provides uploads and downloads.

Saved workspace files and the app profile survive stop/start. Unsaved in-memory work is not a backup. Deleting a Codespace deletes its storage: download important projects first. Generated projects are excluded from Git, so pushing source changes does not back up your uploads.

## Run your own session

The direct editor link is private to the repository owner. Other users can [create their own workspace](https://codespaces.new/bgrubbs1/inkscape/tree/web-app) on the `web-app` branch. Select the browser configuration if GitHub asks. Use your own included allocation and keep the forwarded editor port Private.

For a local Docker host, run this from the repository root:

```powershell
docker compose -f .devcontainer/browser/compose.yaml up --build --detach desktop
```

Then open `http://localhost:3000`. The supplied port binding is loopback-only. External hosting requires authenticated HTTPS and a deliberately configured deployment. To stop the local session:

```powershell
docker compose -f .devcontainer/browser/compose.yaml stop
```

## How it is hosted

GitHub Pages serves the static launch page. The full native application runs in the Codespace container and is streamed to your browser. Each repository has its own app session, files and private editor URL. Compute is used while running; stored files also consume the storage allocation. Stop unused sessions from [GitHub Codespaces](https://github.com/codespaces).

The `web-app` devcontainer keeps the same pinned native runtime while omitting automatic Copilot extension installation and hiding AI features. Existing app sessions keep their current branch/configuration until you deliberately update them; a README update does not rebuild or reset a running editor.

## Optional Copilot integration

Copilot is not needed for the web GUI. The separate [integration branch](https://github.com/bgrubbs1/inkscape/tree/web-copilot) contains the existing MCP setup and [Copilot instructions](https://github.com/bgrubbs1/inkscape/blob/web-copilot/COPILOT-WORKSPACE.md). Enabling it requires an eligible sign-in and applicable tool permissions. The normal editor remains usable without it.

## Project links

- [Browser guide](../WEB-EDITOR.md)
- [Native workflow evidence](../site-validation.json)
- [Upstream Inkscape](https://gitlab.com/inkscape/inkscape)

This is a personal deployment, not an official upstream web service. Upstream application and vendored component licenses remain in their original locations.

## Independent variants

- [Normal native editor](https://github.com/bgrubbs1/inkscape/tree/web-app): no AI required.
- [Personal Copilot variant](https://github.com/bgrubbs1/inkscape/tree/web-copilot): official client enabled; personal-account native tool check passed.

See [the verification record](../ASSISTANT-VALIDATION.json) for recorded workflows and limits. GitHub Pages serves the app entry; the variants are source branches and require their own deliberately selected runtime configuration.
