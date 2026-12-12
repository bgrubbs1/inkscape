"""Engines: the modules that actually do the work.

Each engine is importable on its own and knows nothing about MCP. Tools in
`inkscape_mcp/tools/` adapt them to the protocol. That split is what makes the
architecture replaceable: swapping the protocol layer, or the way Inkscape is
invoked, leaves every engine untouched.
"""
