# Using Inkscape in the browser

Usage: open [the web home](https://bgrubbs1.github.io/inkscape/) to enter the native app. Use [connection help](https://bgrubbs1.github.io/inkscape/start.html) if its session needs to be resumed.

## Normal mode

The full native GUI works without Copilot. Use [Open Inkscape](https://legendary-carnival-vjj7vjx545phwv7x-3000.app.github.dev/) for the application. [Start / resume](https://github.com/codespaces/legendary-carnival-vjj7vjx545phwv7x) opens GitHub’s workspace, which starts the app services. Wait until the workspace connects, then return to the editor tab. Automatic browser opening can be blocked by browser settings, so the direct editor link remains available.

## Small assistant window

The native browser client includes a compact Copilot button. It opens the connected official workspace in a small separate window using its own sign-in and approvals. No prompt is sent automatically. If popups are blocked, use the regular-tab link. A work seat and enabled client remain prerequisites for AI use. The editor itself needs neither.

## Save, export and download

Save a native `.svg` project through the application’s File menu. Choose `/workspace/.browser-projects/` as the project folder. Use the native export commands for finished images. Open the side toolbar’s Files panel to upload inputs or download outputs.

Saved files persist across stop/start. Save before stopping, and download backups before deleting the Codespace. This session’s files are separate from other app sessions. Git excludes project uploads and generated outputs.

## If the editor is unavailable

1. Resume this app’s session and wait for GitHub to finish connecting.
2. Reopen the direct editor link. In the code workspace, port 3000 is also available from the Ports panel; choose Open in Browser.
3. If the application was closed inside the session, reopen it from the native session menu. Restarting a Codespace stops unsaved app state, so save first whenever possible.
4. If GitHub reports a concurrency or included-usage limit, follow that stated limit. Do not create extra sessions or enable paid overages as a workaround.

## Access and hosting

Keep the forwarded port Private. It includes the native app, file access and session tools. The provided local Docker binding is loopback-only. A new external deployment requires authenticated HTTPS; it is not created by publishing the static Pages site.

This owner session uses the existing tested native container. New `web-app` workspaces omit automatic Copilot extension installation and hide AI features. The optional Copilot branch is separate; use it only when AI assistance is wanted and authorized.


## Verification

Native runtime: Inkscape 1.4.2. Recorded workflow: Native path union, saved SVG reopening, fill changes and verified PNG export. See [site-validation.json](site-validation.json). Work-PC network access and large/GPU workloads are outside those recorded checks.
