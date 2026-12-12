"""inkscape-mcp-server -- a dependency-free MCP server for Inkscape 1.2+.

Layered so that each layer can be replaced without disturbing the others:

    protocol.py    MCP over JSON-RPC. Knows nothing about Inkscape.
    toolkit.py     the @tool registry. Knows nothing about what tools do.
    tools/         thin adapters: validate arguments, call an engine, return a result.
    runner.py      the only place Inkscape is invoked, behind a swappable Backend.
    engines/       the modules that do the work. Import and test standalone.

That separation is deliberate. When a capability turns out to be impossible through
Inkscape's action table -- which happens often, see docs/inkscape-findings.md -- the
fix is a new engine and a new tool, with nothing else touched. And when the transport
or the execution strategy changes, no engine notices.

Standard library only. No pip install, nothing to break on upgrade.
"""
from .config import SERVER_NAME, SERVER_VERSION

__version__ = SERVER_VERSION
__all__ = ["SERVER_NAME", "SERVER_VERSION", "__version__"]
