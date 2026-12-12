---
applyTo: "tools/copilot_apps/**,creative-recipes/**,COPILOT-WORKSPACE.md"
---
Use the creative-APP MCP server for native application work. Call APP_status first and choose a recipe matching the reported version. Blender uses Python/bpy; GIMP 2 uses Scheme, GIMP 3 Python/GI; Inkscape edits SVG source rendered by the real app. Save new recipes in creative-recipes/. Read the synthetic examples in tools/copilot_apps/fixtures/.

Review recipes before running: their process has ordinary native-app user permissions. Retain normal Copilot approval. Use APP_run_script with a repository-relative recipe and optional copied input; poll APP_job_status until complete or error, then inspect APP_preview. Report exact native artifacts and runtime versions. A queued job, generated source, or tool listing is not an executed edit. Diagnose log_tail on failure. Preserve original documents and do not infer engineering dimensions from a picture. Do not claim parity or perfection without destination acceptance. Use only files the user has authorized for the currently signed-in service.
