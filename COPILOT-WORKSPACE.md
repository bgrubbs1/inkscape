# Copilot native application workspace


## Windows setup

Install Python 3.10 or later, Git, the native app, and the official Copilot client. Open this branch in VS Code. Run these commands from this repository in Windows PowerShell 5.1:

```powershell
powershell.exe -NoProfile -File .\Setup-Copilot.ps1 -App inkscape
powershell.exe -NoProfile -File .\Setup-Copilot.ps1 -App inkscape -Configure
powershell.exe -NoProfile -File .\Test-NativeApps.ps1 -App inkscape
```

Bare setup inspects only. `-Configure` merges the repository MCP entry, preserves other servers, backs up changed JSON, and records this machine's versions and source hashes in `creative-machine.json`. Existing JSON with comments must be resolved before writing; no configuration is silently discarded. `-PythonExe C:\Python312\python.exe` selects a specific existing interpreter. No Python package installation is needed. `CREATIVE_BLENDER_EXE`, `CREATIVE_GIMP_EXE`, and `CREATIVE_INKSCAPE_EXE` can select already-installed executables before setup. Keep machine-generated settings/backups local.

In VS Code, sign in to GitHub Copilot, trust this reviewed repository, run **MCP: List Servers**, and start `creative-inkscape`. Normal tool approval stays enabled. The server does not override organization MCP policy. See [VS Code MCP configuration](https://code.visualstudio.com/docs/agents/run/manage-mcp-servers).

Copilot CLI can load `.mcp.json` from this repository. For an explicit acceptance session, start it from this folder with:

```powershell
copilot --additional-mcp-config '@.mcp.json'
```

Complete sign-in through the official client on that PC. Do not copy credentials, device codes, or a personal account into a work environment. Use the account and repository access approved for that environment.

## Ask Copilot to execute the acceptance

Paste this in Copilot agent mode after it has discovered the server:

> Use the creative-inkscape MCP server. Inspect inkscape_status. Run the existing matching synthetic recipe in tools/copilot_apps/fixtures/ with inkscape_run_script. Poll inkscape_job_status until finished. Inspect inkscape_preview. Report the exact app version, job ID and native project filename. Do not report success from a tool listing or queued job.

Fixtures: Blender `blender.py`; GIMP 2 `gimp2.scm`; GIMP 3 `gimp3.py`; Inkscape `inkscape.svg`. To edit other files, have Copilot write a new recipe under `creative-recipes/` and review it before approval. Inputs selected with `input_file` are copied; outputs are in a unique `.creative-runs/JOB_ID/output/` folder. For Inkscape, edit SVG source and pass its path as `script`; the installed Inkscape validates/renders that source.

These are file-oriented native operations, not a live selection/undo connection to an already-open document. Blender supports Python/bpy, GIMP uses its version-specific batch interface, and Inkscape renders edited SVG. App recipes run with normal user permissions and can access files or network resources just like a locally run script; path checks and job timeouts are not an OS sandbox. Maximum job time is 300 seconds, selected input 32 MiB, recipe 128 KiB, and a returned PNG preview 8 MiB. Large projects and interactive plugins need their own acceptance.

## Browser workspace

Rebuild the existing codespace after pulling this commit. Its code container uses queue mode; an unprivileged worker in the native desktop container executes the same recipes. Keep port 3000 private. Optional Copilot is enabled in the editor, but sign-in, entitlement, approval and organization policy still apply. Native projects and previews are visible in the desktop file panel under `/workspace/.creative-runs/`; open the completed artifact using the app's File > Open command.

Run the native browser acceptance in the codespace terminal:

```bash
python3 tools/copilot_apps/acceptance.py --workspace /workspace --app inkscape --mode queue
```

## Transfer and parity

Transfer this branch or the supplied source bundle. Run setup and native acceptance on the destination with its own Copilot sign-in. Compare against the source machine's saved `creative-machine.json`:

```powershell
powershell.exe -NoProfile -File .\Setup-Copilot.ps1 -App inkscape -Baseline 'D:\Transfer\source-creative-machine.json'
```

A version, Python, or bridge hash mismatch fails the comparison. Matching that manifest is a prerequisite, not proof of complete parity: GPU/drivers, fonts, plugins, policies and Copilot client/model can differ. Run the same Copilot-driven acceptance on the destination too. Browser Linux images and native Windows installs are separate runtimes and are not claimed to match each other.

## Verification recorded on December 12, 2026

On the Windows test machine the bridge created native projects, reopened Blender/GIMP projects, rendered PNG previews, verified dimensions and SHA-256 hashes, and preserved input recipes: Blender 5.1.1, GIMP 2.10.36, Inkscape 1.2. Five regression tests on Windows and macOS cover protocol recovery, path escapes, staged input preservation, changed preview rejection, process deadlines, and configuration preservation/idempotence.


The browser queue passed native SVG/PNG/hash acceptance using Inkscape 1.4.2 after registering the worker as a native s6 service. VS Code started the repository MCP server and discovered all four tools. This is client connection proof; a Copilot model-driven run still requires sign-in.
