# AGENTS.md

Guidance for coding agents and contributors working in this repository.
Read this before changing anything.

## What this is

`inkscape-mcp-server` is a **dependency-free MCP server for Inkscape 1.2+**. Standard
library only, no `pip install`, no FastMCP, no pydantic. 23 tools, ~5,600 lines of
Python, speaking MCP over stdio.

- **Entry point:** `server.py`, bootstrap only; everything lives in `inkscape_mcp/`
- **Run it:** `python server.py` (stdio) · `python server.py --check` (self-test)
- **Health check:** `server_info operation="selftest"` before debugging anything

## The one rule that matters

**Verify against the running Inkscape binary. Never trust the action registry,
the documentation, or the source.**

This project exists because the other Inkscape MCP servers call actions that do not
exist, and Inkscape exits `0` anyway, so they report success while doing nothing.
Every capability here was confirmed by running it and inspecting the output file.

`data/inkscape_actions.json` is extracted from the Inkscape **source** and lists 348
actions. It is an index, **not** a contract: `fit-canvas-to-drawing` is in it, is marked
app-scoped, and is absent from the shipped 1.4.2 binary entirely. See
[docs/inkscape-findings.md](docs/inkscape-findings.md) for every verified trap.

When you add a capability:

1. Run the action chain by hand against a real file first.
2. Check the **output file**, not the exit code.
3. If it silently does nothing, do it in an engine instead and say so in the docstring.
4. Add a check to `server_info operation="selftest"` if it is core.

## Architecture in one paragraph

Layered so each layer can be replaced without disturbing the others: `protocol.py`
(MCP framing, knows nothing about Inkscape) → `toolkit.py` (the `@tool` registry, knows
nothing about what tools do) → `tools/` (thin adapters, grouped by domain) →
`runner.py` (the only place Inkscape is invoked, behind a swappable `Backend`) and
`engines/` (pure Python that does the work, importable and testable alone). Full
picture in [docs/architecture.md](docs/architecture.md).

## Adding a tool

One decorator, in the `tools/` module for its domain. No central list to edit:

```python
@tool("svg_recolour", group="svg",
      params="input_path output_path colors",
      summary="Remap every fill and stroke to a supplied palette. …")
def svg_recolour(a):
    guard = requires(ENGINE, "recolour")
    if guard:
        return guard
    return ENGINE.recolour(a["input_path"], a["output_path"], a.get("colors"))
```

Then: add any new parameter names to `PARAMS` in `inkscape_mcp/schema.py`, and add a new
engine to `ENGINE_NAMES` in `tools/server_ops.py` so diagnostics can see it.
`server_info operation="diagnostics"` fails loudly if a tool declares a parameter the
schema table does not know.

## Tool naming

`<group>_<action>`, snake_case. Groups: `path` `object` `document` `svg` `export`
`action` `extension` `server`. The group prefix makes the tool list scannable and
mirrors the module layout, `path_boolean` lives in `tools/path_ops.py`.

The server name is `inkscape-mcp-server` everywhere: repo, MCP config key,
`serverInfo.name`, `--app-id-tag`, log lines. There is no second product name.

## Documentation map

| Document | Read it when |
|---|---|
| [docs/inkscape-findings.md](docs/inkscape-findings.md) | **Before calling any Inkscape action**, the verified traps |
| [docs/architecture.md](docs/architecture.md) | You need to know how the layers fit together |
| [docs/tool-reference.md](docs/tool-reference.md) | You need the parameters for any of the 23 tools |
| [CONTRIBUTING.md](CONTRIBUTING.md) | You are adding a tool, an engine, or a test |
| [docs/compatibility-notes.md](docs/compatibility-notes.md) | Notes on a related project, and why verification is done this way |
| [CHANGELOG.md](CHANGELOG.md) | You want to know what changed between versions |

## House style

- **Standard library only.** Do not add a runtime dependency without agreeing the
  change first. Every feature so far has had a standard-library route.
- **Never report success you have not verified.** `run_actions(..., expect=path)` checks
  existence, size, and a fresh mtime. Use it for every Inkscape call.
- **Errors teach.** A failure says what went wrong, why, and the tool call that fixes it.
- **Comment the *why*, especially the surprises.** Every workaround for an Inkscape
  defect carries its reproduction in the docstring, so the next person does not "fix" it
  back to the broken version.
- **Engines never import from the MCP layers.** If an engine needs `ok()`/`fail()`, it is
  doing a tool's job.
- Line length ~92. Section headers use `# ─── name ───`.
