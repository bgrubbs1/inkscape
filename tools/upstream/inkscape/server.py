#!/usr/bin/env python3
"""inkscape-mcp-server -- entry point for a cloned checkout.

Everything of substance lives in the inkscape_mcp package. This file exists so the
server runs with a plain `python server.py` and no installation step; an installed
copy gets the same behaviour through the `inkscape-mcp-server` console script.

    python server.py                              speak MCP over stdio
    python server.py --check                      run the self-test and exit
    python server.py --check --require-inkscape   ... and fail if Inkscape is absent
    python server.py --version
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from inkscape_mcp.__main__ import main                          # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
