"""Identity, paths, and locating the Inkscape binary.

Everything that the rest of the package treats as a constant lives here, so there is
exactly one place to look when something is wrong with the environment.
"""
import os
import shutil

SERVER_NAME = "inkscape-mcp-server"
SERVER_VERSION = "2.2.0"
PROTOCOL_VERSION = "2024-11-05"

PKG_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(PKG_DIR, "data")
ACTIONS_DB = os.path.join(DATA_DIR, "inkscape_actions.json")
VERSION_STAMP = os.path.join(DATA_DIR, ".actions_version")

# Candidate install locations, in the order they are tried after $INKSCAPE_BIN and PATH.
BINARY_CANDIDATES = (
    r"C:\Program Files\Inkscape\bin\inkscape.exe",
    r"C:\Program Files (x86)\Inkscape\bin\inkscape.exe",
    "/usr/bin/inkscape",
    "/usr/local/bin/inkscape",
    "/var/lib/flatpak/exports/bin/org.inkscape.Inkscape",
    "/Applications/Inkscape.app/Contents/MacOS/inkscape",
)


def find_inkscape():
    """Locate the Inkscape binary, or return None.

    Order: $INKSCAPE_BIN, $INKSCAPE_PATH, PATH, then the usual install locations.
    Returning None is not fatal -- every pure-Python tool still works, and
    `server_info` reports the binary as NOT FOUND rather than the server refusing
    to start.
    """
    for var in ("INKSCAPE_BIN", "INKSCAPE_PATH"):
        p = os.environ.get(var)
        if p and os.path.exists(p):
            return p
    found = shutil.which("inkscape")
    if found:
        return found
    for c in BINARY_CANDIDATES:
        if os.path.exists(c):
            return c
    return None


INKSCAPE = find_inkscape()
