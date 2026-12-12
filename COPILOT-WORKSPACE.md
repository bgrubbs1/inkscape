# inkscape browser studio with Copilot

This branch integrates the selected upstream MCP project in tools/upstream/inkscape/. UPSTREAM.json records its immutable source commit and license. Runtime dependencies are pinned with package hashes; the native browser image is pinned by OCI digest. Upstream source and license files are retained without modification.

Open the existing GitHub Codespace, select this branch and rebuild its `.devcontainer/browser` configuration. Keep forwarded port 3000 Private. The normal app opens in its browser tab. VS Code's Copilot uses `creative-inkscape` from `.vscode/mcp.json`; run **MCP: List Servers**, start it, and use the tools it reports. Sign in to the official Copilot client with the account approved for these files. Its authentication stays on that host.

The native engine runs in the desktop container. A persistent, user-only Unix socket carries the upstream server's stdio to the code container; native documents are not translated to Java or Rust. Blender and GIMP control the open application. The selected Inkscape upstream edits SVG files and renders exports; it does not synchronize unsaved GUI selections. A 30 FPS CPU stream with H.264 first is the baseline. A verified GPU host can be evaluated later; GPU speed has not been measured here. Exported project/image resolution is independent of stream frame rate.

GIMP's site image upgrades to the official GIMP 3.2.8 AppImage, checked against the publisher's SHA-256 and extracted at build time. No FUSE or privileged container is required. Blender's add-on and GIMP's plug-in use isolated site profiles; existing documents in .browser-projects/ and older profiles are preserved. Blender telemetry, update checks and external generator tools are disabled in this configured MCP surface.

## Verification

Inside the Codespace terminal:

```bash
python3 tools/site_mcp/acceptance.py --app inkscape
```

This invokes the actual upstream MCP tools, checks native project/export files and a returned PNG preview, and records SHA-256 receipts in `.creative-runs/`. It uses synthetic content in the site's isolated profile. It is an MCP/native acceptance test, not a Copilot model-driven run.

Then ask Copilot:

> Use creative-inkscape. Check the native app status. Create a small synthetic edit using its upstream tools, save a new native project and PNG under .creative-runs/, inspect its returned preview, and report the actual version and output paths. Do not report success just because tools were discovered.

For the same site stack on a Docker host, from this repository:

```powershell
docker compose -f .devcontainer/browser/compose.yaml up -d --build desktop
```

Open `http://localhost:3000` on that host. This is loopback-only local access; an external deployment requires authenticated HTTPS. Copilot CLI on that host can use the repository `.mcp.json` to launch the same upstream server with `docker compose exec`. It does not need a separate native desktop installation. Stop the local stack when finished:

```powershell
docker compose -f .devcontainer/browser/compose.yaml stop
```

GitHub Pages hosts the static entry page only. It cannot run these native engines; included Codespaces sessions provide the backend and must be stopped after use. No paid hosting, payment method, third-party model key or metered overage is configured.

## Current validation state

Verified on 2026-12-12 in the actual GitHub Codespaces browser environments:

| Application | Native runtime | Upstream tools | Checked workflow |
| --- | --- | --- | --- |
| Blender | 5.3.1 | 5 local tools | Create dimensioned mesh, save .blend, CPU render, return PNG; reopen .blend through browser File Open and verify 4 x 2 x 1 dimensions; repeat MCP workflow after reopening |
| GIMP | 3.2.8 | 86 | Create image/layer, save XCF, export PNG, return preview; reopen saved XCF and verify 160 x 120 dimensions and two layers |
| Inkscape | 1.4.2 | 23 | Upstream selftest, native path union, SVG save/read, native PNG export and returned preview |

Actual Copilot requests in the official Codespaces client also passed: Blender object-location edit/readback, GIMP layer creation/readback, and Inkscape fill change with separate SVG/PNG output. The Inkscape output was independently checked for unchanged path geometry, #ffcc00 fill and a 160 x 120 PNG, then reopened in the browser editor. Copilot used its included Standard routing. Manual permissions remained enabled, with each test call approved once.

Four transport regression tests passed; all three Compose configurations validated; the 32 Blender, 7 GIMP and 47 Inkscape vendored source files remain byte-identical to their pinned upstreams. Native acceptance receipts and output hashes are saved under `.creative-runs/` in each Codespace. `site-validation.json` records the observed checks and tested implementation commits.

Fixed during validation: Blender's persistent stock launch file skipped the new add-on; GIMP's extracted AppImage initially denied access to the normal app user. Stock Blender launch files are migrated with a backup, and the GIMP image now checks its version as the normal app user during build. Copilot guidance now applies throughout the repository; an unrequested Inkscape clone was blocked before execution, and the corrected style-only test passed.

These checks cover the workflows above. They do not establish that every native feature or every Copilot response is correct. Work-PC browser access, large projects and heavy/GPU rendering remain untested. Blender's upstream safe mode stays enabled; it blocks scripted .blend library loading, so native reopening was verified through the editor. Inkscape's MCP interface edits saved SVGs; unsaved GUI selections are not synchronized. Its analysis tools summarize geometry and dimensions rather than exact CSS values, so use Copilot's normal file-read tools for exact saved-style verification.

## Saving and stopping

Save native projects under `/workspace/.browser-projects/` or another deliberate workspace folder. These generated documents are excluded from Git; publishing source does not back them up. Download a copy through the editor's Files panel before deleting a Codespace. Save before stopping: unsaved app state is not a backup. Closing a browser tab does not stop the Codespace; stop it from GitHub when finished.
