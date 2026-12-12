"""The Inkscape action registry, and what it can and cannot tell you.

`data/inkscape_actions.json` is extracted from the Inkscape **source tree** by
`scripts/extract_actions.py`. It is an index for discovery, NOT a contract with your
installed binary:

  - `fit-canvas-to-drawing` is listed here as app-scoped, and the shipped 1.4.2 binary
    does not expose it at all.
  - `vacuum-defs` is listed and accepted by the binary, and does nothing headlessly.

Both are documented in docs/inkscape-findings.md. Treat every entry as a hypothesis to
be tested against the binary, which is what `runner.py` does.
"""
import json
import os
import subprocess
import sys

from .config import ACTIONS_DB, INKSCAPE, VERSION_STAMP

# Actions that CRASH Inkscape 1.4.2 (verified on a trivial document).
# Inkscape prints "Emergency save activated!" and the process exits, so these are
# refused up front rather than called and recovered from.
CRASHERS = {
    "text-convert-to-glyphs":
        "text-convert-to-glyphs crashes Inkscape 1.4.2 (Emergency save, process "
        "exits) even on a single <text> element. Use path_convert kind='object-to-path' "
        "instead - it outlines text correctly, verified on the same file.",
}

# Verified dead: present in the source-extracted registry, absent from the 1.4.2
# binary. Maps the dead name to the action that actually works.
DEAD_ENTRIES = {
    "fit-canvas-to-drawing":
        "page-fit-to-selection (with nothing selected it fits the drawing; its own "
        "help text says so). Verified to return true Bezier bounds where attribute "
        "arithmetic crops the curve.",
}

# Verified silent no-ops: accepted by the binary, and they change nothing headlessly.
SILENT_NOOPS = {
    "vacuum-defs":
        "accepted but does nothing headlessly on 1.4.2, in every ordering tested. "
        "The GUI equivalent document-cleanup is window-scoped. Use svg_optimize, "
        "which prunes unreferenced defs in Python.",
}


def load():
    """Load the registry as {name: entry}. Missing or corrupt file -> {}."""
    if not os.path.exists(ACTIONS_DB):
        return {}
    try:
        with open(ACTIONS_DB, encoding="utf-8") as fh:
            return {a["name"]: a for a in json.load(fh)}
    except (OSError, ValueError, KeyError):
        return {}


def refresh_if_stale():
    """Warn when the registry was built from a different Inkscape than the one installed.

    Action names have moved between Inkscape releases (they did between 1.1 and 1.2),
    so a stale registry produces confidently wrong scope answers. Regenerates from
    $INKSCAPE_SRC when a source checkout is present; otherwise returns a warning
    string that surfaces in `server_info`.
    """
    if not INKSCAPE:
        return None
    try:
        out = subprocess.run([INKSCAPE, "--version"], capture_output=True, text=True,
                             timeout=30).stdout.strip()
        version = out.splitlines()[0] if out else ""
    except (OSError, subprocess.SubprocessError, IndexError):
        return None
    if not version:
        return None

    previous = ""
    if os.path.exists(VERSION_STAMP):
        try:
            with open(VERSION_STAMP, encoding="utf-8") as fh:
                previous = fh.read().strip()
        except OSError:
            previous = ""
    if previous == version:
        return None

    src = os.environ.get("INKSCAPE_SRC")
    gen = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                       "scripts", "extract_actions.py")
    note = f"Inkscape changed: '{previous or 'unknown'}' -> '{version}'."
    if src and os.path.isdir(src) and os.path.exists(gen):
        try:
            subprocess.run([sys.executable, gen, src], capture_output=True, timeout=180)
            note += " Regenerated the action registry from $INKSCAPE_SRC."
        except (OSError, subprocess.SubprocessError) as ex:
            note += f" Could not regenerate ({ex})."
    else:
        note += (" Set $INKSCAPE_SRC to an Inkscape source checkout and re-run "
                 "scripts/extract_actions.py; action scope data may be stale.")
    try:
        os.makedirs(os.path.dirname(VERSION_STAMP), exist_ok=True)
        with open(VERSION_STAMP, "w", encoding="utf-8") as fh:
            fh.write(version)
    except OSError:
        pass
    return note


STALE_NOTE = refresh_if_stale()
REGISTRY = load()
WINDOW_ONLY = {n for n, a in REGISTRY.items() if a.get("scope") == "win"}
APP_SCOPED = {n for n, a in REGISTRY.items() if a.get("scope") == "app"}


def explain_unknown(name):
    """Explain why Inkscape rejected an action, as specifically as possible.

    Four distinct cases, because "unknown action" is useless on its own and the
    caller is a model deciding what to try next.
    """
    base = name.split(":")[0]
    if base in DEAD_ENTRIES:
        return (f"'{base}' is in the source-extracted registry but this Inkscape build "
                f"does not expose it (it is absent from --action-list). Use "
                f"{DEAD_ENTRIES[base]}")
    if base in WINDOW_ONLY:
        return (f"'{base}' is WINDOW-scoped: it needs a running Inkscape GUI and "
                f"cannot be called headlessly. Search for an app-scoped equivalent "
                f"with action_find.")
    if base in REGISTRY:
        return (f"'{base}' IS in the action registry extracted from the Inkscape "
                f"source, but this Inkscape build does not expose it at runtime. The "
                f"registry tracks the source, not your binary. Use action_find to "
                f"search for a working equivalent.")
    near = [n for n in REGISTRY if base in n and n != base][:4]
    return (f"'{base}' is not a known action."
            + (f" Did you mean: {', '.join(near)}?" if near else
               " Use action_find to search the registry."))
