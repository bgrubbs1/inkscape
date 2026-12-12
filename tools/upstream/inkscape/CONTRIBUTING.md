# Contributing

## Running it

```bash
python server.py                              # MCP stdio server
python server.py --check                      # self-test, exit 0 if nothing failed
python server.py --check --require-inkscape   # ... and fail if Inkscape is absent
python server.py --version
```

Nothing to install. Python 3.9+ and an Inkscape 1.2+ binary.

Installed copies get the same interface through the `inkscape-mcp-server` console
script, or `python -m inkscape_mcp`. Both call `inkscape_mcp/__main__.py`; `server.py`
is a 20-line shim so a clone runs without installing.

Inkscape is located via `INKSCAPE_BIN`, `INKSCAPE_PATH`, `PATH`, then the usual
per-platform install locations. A missing binary is **not** fatal: every pure-Python
tool still works and `server_info` reports the binary as NOT FOUND.

## Layout

```
server.py                     entry point: bootstrap and banner, ~45 lines
inkscape_mcp/
  config.py    result.py    actions.py   runner.py
  toolkit.py   schema.py    protocol.py
  tools/       thin protocol adapters, grouped by domain
  engines/     the modules that do the work
  data/        inkscape_actions.json, .actions_version
scripts/       extract_actions.py
```

The layering and what each layer may depend on is in
[architecture.md](docs/architecture.md). The short version: **engines never import from the
MCP layers**. If an engine reaches for `ok()` or `fail()`, it is doing a tool's job.

## Driving it by hand

The server is a line-oriented JSON-RPC loop on stdin/stdout, so it is testable without
an MCP client:

```python
import json, subprocess, sys
reqs = [
  {"jsonrpc":"2.0","id":1,"method":"initialize","params":{}},
  {"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}},
  {"jsonrpc":"2.0","id":3,"method":"tools/call",
   "params":{"name":"server_info","arguments":{"operation":"selftest"}}},
]
inp = "\n".join(json.dumps(r) for r in reqs) + "\n"
p = subprocess.run([sys.executable, "server.py"], input=inp,
                   capture_output=True, text=True, timeout=300)
for line in p.stdout.splitlines():
    print(json.loads(line))
print(p.stderr)
```

Engines are importable standalone, which is the fastest way to iterate:

```python
from inkscape_mcp.engines import optimize, analyze
optimize.optimize("in.svg", "out.svg", precision=2)
analyze.analyze("in.svg", "quality")
```

## The self-test

```bash
python server.py --check
```

Six checks: tool-schema integrity, Inkscape PNG export, boolean union through the
automatic `object-to-path` chain, the Python optimiser, the validator, and the analyser.
It deliberately covers **both** execution paths, because they fail in completely
different ways. **Run it after every change.**

A check has three outcomes. Without an Inkscape binary the two action-backed checks
report **SKIP**, not FAIL, and the exit code stays 0, that is what lets CI run the
Python half on a runner with no Inkscape. Pass `--require-inkscape` to turn a skip into
a failure, which is what the Inkscape-backed CI jobs do so a broken install is caught
instead of quietly reducing coverage.

Add a check here when you add anything core, it is the closest thing to a test suite.

## Adding a tool

1. **Verify the capability by hand first.** Run the action chain against a real file and
   look at the output. See [inkscape-findings.md](docs/inkscape-findings.md) for how often the
   obvious route silently does nothing.

2. **Pick the route.** Working action → `run_actions()`. Bundled `.inx` →
   `extension_run`. Neither → an engine, with the evidence in its docstring.

3. **Write the engine** if it is more than ~50 lines. Pure Python, no MCP imports, plain
   dict in and out, `inkscape_mcp/engines/`.

4. **Add the tool** to the `tools/` module for its domain, with the decorator:

   ```python
   ENGINE = engine("recolour")

   @tool("svg_recolour", group="svg",
         params="input_path output_path colors",
         summary="Remap every fill and stroke to a supplied palette. Pure Python; "
                 "Inkscape has no headless action for this.")
   def svg_recolour(a):
       guard = requires(ENGINE, "recolour")
       if guard:
           return guard
       return ENGINE.recolour(a["input_path"], a["output_path"], a.get("colors"))
   ```

   The `summary` is what a model reads to decide whether to call the tool. Say what it
   does **and why it exists**, especially when it works around a verified Inkscape defect.

5. **Add new parameter names to `PARAMS`** in `inkscape_mcp/schema.py`, with a type and a
   one-line description. `params` on the decorator is a whitelist into that table.

6. **Add a new engine to `ENGINE_NAMES`** in `tools/server_ops.py` so diagnostics see it.

7. **Document it** in [tool-reference.md](docs/tool-reference.md).

Run `python server.py --check`. The `tool schemas resolve` check fails if any tool
declares a parameter the schema table does not know, that catches a typo in `params`
before a caller ever sees it.

## Adding a tool group

New domain? Add `tools/<group>_ops.py` and one line to `MODULES` in
`tools/__init__.py`. A module that raises on import is recorded in `FAILED` and
reported by diagnostics rather than taking the server down.

## Changing how Inkscape is invoked

Subclass `Backend` in `runner.py` and install it with `set_backend()`. No tool changes:
they all go through `run_actions()`. This is how persistent shell mode will land.

It must not ship without a hard timeout and an automatic restart path: a hung shell
would otherwise block every call after it, and document state persisting between chains
means one bad chain can poison later ones.

## Conventions

- **Standard library only.** Do not add a runtime dependency without agreeing the change first.
- **`run_actions(..., expect=output_path)`** for every Inkscape call. No exceptions.
- **Comment the surprises.** A workaround without its evidence gets "fixed" back to the
  broken version by the next person.
- **Errors name the fix.**
- **Report partial success as partial.** Return what worked *and* what failed.
- Line length ~92. Section headers use `# ─── name ───`.

## Regenerating the action registry

```bash
python scripts/extract_actions.py /path/to/inkscape/src/actions
```

The server does this automatically when `data/.actions_version` does not match the
installed Inkscape **and** `$INKSCAPE_SRC` points at a checkout. Otherwise it warns, and
the warning surfaces in `server_info` as `stale_note`.

The registry describes the **source**, not your binary, see
[inkscape-findings.md](docs/inkscape-findings.md) §3. When you verify a divergence, record it
in `actions.py` as a `DEAD_ENTRIES` or `SILENT_NOOPS` entry so the error message can name
the working alternative.

## CI

`.github/workflows/ci.yml` runs three jobs on every push and pull request:

| Job | What it proves |
|---|---|
| `python` | The pure-Python half works on Linux, macOS and Windows across Python 3.9–3.13, and a missing Inkscape degrades gracefully. Also asserts 23 tools, each with a description and parameters. |
| `inkscape` | With a real Inkscape installed (Linux and Windows), all six checks pass under `--require-inkscape`. Linux runs it under `xvfb-run`, because Inkscape wants a display even for `--actions` work. |
| `package` | The wheel builds, installs into a clean venv, the console script runs, and the 348-action registry survived packaging, the failure mode a `pyproject.toml` mistake usually produces. |

To reproduce the packaging job locally:

```bash
python -m pip install build
python -m build
python -m venv /tmp/venv && /tmp/venv/bin/pip install dist/*.whl
/tmp/venv/bin/inkscape-mcp-server --check
```

## Client configuration

```json
{
  "mcpServers": {
    "inkscape-mcp-server": {
      "type": "stdio",
      "command": "python",
      "args": ["/path/to/inkscape-mcp-server/server.py"],
      "env": { "INKSCAPE_BIN": "/path/to/inkscape" }
    }
  }
}
```
