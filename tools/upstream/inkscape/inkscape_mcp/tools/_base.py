"""What every tool module needs, in one import.

Tool modules are thin: they validate arguments, call an engine or build an action
chain, and return a result. Keeping the shared surface here means a tool module's
imports say exactly what that module does.
"""
from ..actions import CRASHERS, REGISTRY as ACTION_REGISTRY, STALE_NOTE, WINDOW_ONLY
from ..config import INKSCAPE, SERVER_NAME, SERVER_VERSION
from ..result import fail, ok, requires
from ..runner import export_tail, run_actions, select
from ..toolkit import tool

__all__ = ["ACTION_REGISTRY", "CRASHERS", "INKSCAPE", "SERVER_NAME", "SERVER_VERSION",
           "STALE_NOTE", "WINDOW_ONLY", "engine", "export_tail", "fail", "ok",
           "requires", "run_actions", "select", "tool"]


def engine(name):
    """Import an engine, returning None when it is unavailable.

    Engines are optional by design: a broken or missing engine disables its own tools
    and leaves the rest of the server working. `requires()` turns the None into a
    clear failure at call time, and `server_info operation='diagnostics'` lists what
    failed to load.
    """
    try:
        module = __import__(f"inkscape_mcp.engines.{name}", fromlist=[name])
    except Exception:                                              # noqa: BLE001
        return None
    return module
