"""Tool modules.

Importing this package registers every tool, because each module applies the @tool
decorator at import time. Adding a group of tools means adding a module here and one
line to MODULES; adding a tool to an existing group means only the decorator.

Order matters only for presentation: tools/list preserves registration order, so the
sequence below is the order a caller sees them in.
"""
from importlib import import_module

MODULES = (
    "path_ops",
    "object_ops",
    "document_ops",
    "svg_ops",
    "export_ops",
    "inkscape_ops",
    "server_ops",
)

#: Modules that failed to import, as {module: error}. Surfaced by server_info
#: diagnostics -- a broken tool module must not take the whole server down.
FAILED = {}


def load():
    """Import every tool module. Returns the names that loaded successfully."""
    loaded = []
    for name in MODULES:
        try:
            import_module(f"{__name__}.{name}")
            loaded.append(name)
        except Exception as ex:                                    # noqa: BLE001
            FAILED[name] = f"{type(ex).__name__}: {ex}"
    return loaded


LOADED = load()
