"""Entry point for an installed copy: `inkscape-mcp-server`, or `python -m inkscape_mcp`.

Cloning the repo and running `python server.py` stays supported and needs no install;
this exists so the console script created by pip has something to call.
"""
import sys

from . import protocol, toolkit
from .config import INKSCAPE, SERVER_NAME, SERVER_VERSION
from .tools import FAILED


def banner():
    from .actions import REGISTRY, WINDOW_ONLY
    sys.stderr.write(
        f"{SERVER_NAME} v{SERVER_VERSION} ready | "
        f"inkscape={INKSCAPE or 'NOT FOUND'} | tools={len(toolkit.REGISTRY)} | "
        f"actions={len(REGISTRY)} ({len(WINDOW_ONLY)} window-scoped)\n")
    if not INKSCAPE:
        sys.stderr.write(f"{SERVER_NAME}: Inkscape not found; set INKSCAPE_BIN. "
                         f"Pure-Python tools still work.\n")
    for mod, err in FAILED.items():
        sys.stderr.write(f"{SERVER_NAME}: tool module '{mod}' failed to load: {err}\n")


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv

    if "--version" in argv:
        print(f"{SERVER_NAME} {SERVER_VERSION}")
        return 0

    if "--check" in argv:
        # --require-inkscape turns "no binary" from a skip into a failure. CI uses it
        # on runners where Inkscape is expected to be installed, so a broken install
        # is caught instead of quietly reducing coverage.
        strict = "--require-inkscape" in argv
        result = toolkit.get("server_info")(
            {"operation": "selftest", "require_inkscape": strict})
        print(result.get("message") or result.get("error"))
        for check in result.get("checks", []):
            mark = ("SKIP" if check.get("skipped")
                    else "PASS" if check["passed"] else "FAIL")
            detail = f": {check['detail']}" if check.get("detail") else ""
            print(f"  {mark} {check['check']}{detail}")
        return 0 if result.get("success") else 1

    banner()
    protocol.serve()
    return 0


if __name__ == "__main__":
    sys.exit(main())
