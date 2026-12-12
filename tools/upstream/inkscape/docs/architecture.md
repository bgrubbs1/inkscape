# Architecture

## The layers

```
                    MCP client (Claude Code, Claude Desktop, …)
                                    │  JSON-RPC over stdio
                                    ▼
  ┌──────────────────────────────────────────────────────────────────────┐
  │ server.py            entry point. ~45 lines. Bootstrap and banner.   │
  ├──────────────────────────────────────────────────────────────────────┤
  │ protocol.py          MCP framing and dispatch.                       │
  │                      Knows nothing about Inkscape.                   │
  ├──────────────────────────────────────────────────────────────────────┤
  │ toolkit.py           @tool registry.  schema.py  per-tool schemas.   │
  │                      Knows nothing about what tools do.              │
  ├──────────────────────────────────────────────────────────────────────┤
  │ tools/               thin adapters, grouped by domain.               │
  │   path_ops  object_ops  document_ops  svg_ops                        │
  │   export_ops  inkscape_ops  server_ops                               │
  ├────────────────────────────────┬─────────────────────────────────────┤
  │ runner.py                      │ engines/                            │
  │   Backend (swappable)          │   pure Python, no MCP knowledge,    │
  │   run_actions() + 4 checks     │   importable and testable alone     │
  │            │                   │                                     │
  │            ▼                   │  optimize  validate  animate        │
  │   Inkscape 1.4.2 binary        │  analyze   canvas    document       │
  │   348 actions · 157 extensions │  svgdoc    geometry  artistic       │
  │   212 preset filters           │  spiro     extensions  filters      │
  └────────────────────────────────┴─────────────────────────────────────┘
```

Each layer depends only on the ones below it. That is what makes the architecture
replaceable, which matters here more than usual: **capabilities keep turning out to be
impossible through Inkscape's action table** (see [inkscape-findings.md](inkscape-findings.md)),
and the fix has to be cheap.

| To change… | Touch | Everything else |
|---|---|---|
| Add a tool | one decorator in a `tools/` module | unchanged |
| Add a capability Inkscape cannot do | new `engines/` module + one tool | unchanged |
| Make Inkscape calls faster (shell mode) | one `Backend` subclass | unchanged, all 23 tools |
| Replace the transport (HTTP, WebSocket) | `protocol.py` | unchanged, every tool and engine |

## Directory layout

```
server.py                     entry point: python server.py [--check]
inkscape_mcp/
  config.py                   identity, paths, Inkscape discovery
  result.py                   ok() / fail() / requires()
  actions.py                  action registry, scope, CRASHERS, DEAD_ENTRIES
  runner.py                   Backend, run_actions(), select(), export_tail()
  toolkit.py                  @tool decorator and REGISTRY
  schema.py                   PARAMS table -> per-tool JSON schema
  protocol.py                 JSON-RPC stdio loop
  tools/
    _base.py                  the shared import surface for tool modules
    path_ops.py               path_boolean path_convert path_geometry path_effect
    object_ops.py             object_transform object_style object_arrange
                              object_clone object_filter object_compose object_query
    document_ops.py           document_edit
    svg_ops.py                svg_optimize svg_validate svg_analyze svg_animate
    export_ops.py             export_file export_batch export_preview
    inkscape_ops.py           action_run action_find extension_run
    server_ops.py             server_info
  engines/                    the modules that do the work
  data/                       inkscape_actions.json, .actions_version
scripts/extract_actions.py    regenerate the registry from an Inkscape source checkout
docs/
```

## Tools versus engines

The split is the core of the design.

**An engine** is pure Python that solves a problem. It takes paths and values, returns a
plain dict, imports nothing from the MCP layers, and can be used from a REPL:

```python
from inkscape_mcp.engines import optimize
optimize.optimize("in.svg", "out.svg", precision=2)
```

**A tool** adapts an engine to the protocol: it validates arguments, calls the engine or
builds an action chain, and returns a result. Tools are deliberately thin, when a tool
grows real logic, that logic belongs in an engine.

Engines are imported lazily through `_base.engine(name)`, which returns `None` on
failure. A broken engine disables its own tools and leaves the other twenty working;
`server_info operation="diagnostics"` reports exactly what failed.

## Adding a tool is one decorator

```python
@tool("svg_optimize", group="svg",
      params="input_path output_path precision minify",
      summary="Prune unreferenced defs, strip editor cruft, round coordinates. …")
def svg_optimize(a):
    guard = requires(OPT, "optimize")
    if guard:
        return guard
    return OPT.optimize(a["input_path"], a["output_path"])
```

There is no central list to update. `tools/__init__.py` imports the modules, the
decorator registers each tool, and `protocol.py` reads the registry. `params` drives
the tool's JSON schema, so the caller sees the parameters that apply to the tool it is
calling rather than a union of every parameter in the server.

## `run_actions()`, the trust boundary

Every Inkscape invocation goes through one function, because every invocation needs the
same four checks that the exit code does not provide:

1. **Input exists**, a missing file means an earlier chain step failed; say that.
2. **stderr scanned for `could not find action for:`**. Inkscape exits `0` on unknown
   actions. The single most important check in the codebase.
3. **Output exists and is non-empty.**
4. **Output has a fresh mtime**, otherwise a stale file from a previous run makes a
   failed export look successful.

Failures are explained by `actions.explain_unknown()`, which distinguishes four cases:
window-scoped, a verified dead registry entry (with the action that actually works),
present in the registry but not in this binary, and a genuine typo with suggestions.

If you are adding an Inkscape call and not using `run_actions`, you are reintroducing
the bug this project exists to prevent.

## The Backend abstraction

`runner.py` executes through a `Backend` object with one method. `SubprocessBackend`
spawns one process per chain, correct, stateless, and unable to be poisoned by a
previous chain.

Persistent shell mode (`inkscape --shell`) is the reason this abstraction exists: it arrives as a second `Backend`
subclass installed with `set_backend()`, and no tool changes. The current backend is
reported by `server_info`.

## Error philosophy

The caller is a model that will act on the message, so every failure names the cause and
the next call:

```
'p1' is <rect> with no 'd'. Run path_convert kind='object-to-path' on it first —
Inkscape's own inset/outset refuses non-paths too.
```

Partial success is reported as partial: `export_batch` returns the layers that exported
**and** the ones that failed, so one bad layer does not hide nineteen good ones. And an
exception escaping a handler becomes a clean failure result with a short traceback —
`toolkit.Tool.__call__` guarantees a tool can never take the server down.

## Returning the image

`export_preview` returns the rendered PNG as an MCP image block, so the calling model
sees its own output. Per v1's notes, this caught every real bug in the project, a chain
that "succeeds" and produces a blank canvas is obvious in a picture and invisible in a
JSON payload.

## Action registry

`data/inkscape_actions.json` holds 348 actions extracted from the Inkscape source by
`scripts/extract_actions.py`: name, scope (`app` 196 / `win` 130 / `group` 22), source
file, description.

`data/.actions_version` stamps the Inkscape version it was built from. On startup the
server compares it against the live binary and, on a mismatch, warns and regenerates
from `$INKSCAPE_SRC` when a checkout is present. The warning surfaces in `server_info`
as `stale_note`.

**The registry describes the source, not your binary.** `actions.py` carries explicit
tables for what has been verified to diverge, `DEAD_ENTRIES` (in the registry, absent
from the binary) and `SILENT_NOOPS` (accepted, does nothing), so a wrong answer becomes
a good error message instead of a silent failure.
