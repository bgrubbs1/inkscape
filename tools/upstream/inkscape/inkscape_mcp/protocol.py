"""MCP over JSON-RPC on stdio.

This layer knows about the protocol and nothing about Inkscape. It reads the tool
REGISTRY and dispatches by name, so tools are added without touching this file --
and so the transport could be replaced without touching any tool.
"""
import json
import sys

from . import schema, toolkit
from .config import PROTOCOL_VERSION, SERVER_NAME, SERVER_VERSION

#: A tool result may carry `_image`, which is lifted out into an MCP image block.
IMAGE_KEY = "_image"

#: Cap on the JSON text block, so one huge listing cannot flood the caller's context.
MAX_TEXT = 20000


def send(obj, out=None):
    stream = out or sys.stdout
    stream.write(json.dumps(obj) + "\n")
    stream.flush()


def _reply(mid, result):
    return {"jsonrpc": "2.0", "id": mid, "result": result}


def _error(mid, code, message):
    return {"jsonrpc": "2.0", "id": mid, "error": {"code": code, "message": message}}


def describe_tools():
    """The tools/list payload, built from the registry."""
    return [{"name": t.name,
             "description": t.summary,
             "inputSchema": schema.build(t.params)}
            for t in toolkit.REGISTRY.values()]


def render_content(result):
    """Turn a tool result dict into MCP content blocks."""
    payload = dict(result)
    image = payload.pop(IMAGE_KEY, None)
    text = json.dumps(payload, indent=1, default=str)
    if len(text) > MAX_TEXT:
        text = (text[:MAX_TEXT]
                + f"\n... truncated at {MAX_TEXT} characters. Narrow the request "
                  f"(a query, a limit, or fewer objects) to see the rest.")
    content = [{"type": "text", "text": text}]
    if image:
        content.append({"type": "image",
                        "data": image["data"],
                        "mimeType": image["mimeType"]})
    return content


def handle(request):
    """Handle one decoded request. Returns a response dict, or None for notifications."""
    mid = request.get("id")
    method = request.get("method")

    if method == "initialize":
        return _reply(mid, {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {"tools": {}},
            "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION}})

    if method == "notifications/initialized":
        return None

    if method == "tools/list":
        return _reply(mid, {"tools": describe_tools()})

    if method == "tools/call":
        params = request.get("params") or {}
        name = params.get("name")
        args = params.get("arguments") or {}
        entry = toolkit.get(name)
        if entry is None:
            near = [n for n in toolkit.REGISTRY if name and name.split("_")[0] in n][:4]
            return _error(mid, -32601,
                          f"unknown tool '{name}'."
                          + (f" Did you mean: {', '.join(near)}?" if near else ""))
        return _reply(mid, {"content": render_content(entry(args))})

    if mid is not None:
        return _error(mid, -32601, f"unknown method '{method}'")
    return None


def serve(stdin=None, stdout=None):
    """Read requests line by line until stdin closes."""
    source = stdin or sys.stdin
    for line in source:
        line = line.strip()
        if not line:
            continue
        try:
            request = json.loads(line)
        except json.JSONDecodeError:
            # A malformed line has no id to reply to; skip it rather than die.
            continue
        response = handle(request)
        if response is not None:
            send(response, stdout)
