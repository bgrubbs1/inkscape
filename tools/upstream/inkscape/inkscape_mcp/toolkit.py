"""Tool registration.

Adding a tool is one decorator. No central list to edit, nothing to keep in sync:

    @tool("svg_optimize", group="svg",
          summary="Prune unreferenced defs, strip editor cruft, round coordinates.",
          params="input_path output_path precision minify")
    def svg_optimize(a):
        return engine.optimize(a["input_path"], a["output_path"])

The decorator records the tool in REGISTRY. `inkscape_mcp/tools/__init__.py` imports
every tool module, which is what populates it. The protocol layer then reads REGISTRY
and never needs to know what any individual tool is.

`params` is the whitelist of parameter names this tool reads. It drives the per-tool
JSON schema, so the model is shown the parameters that matter for the tool it is
calling instead of one giant union of every parameter in the server.
"""
import traceback

from .result import fail

# name -> Tool, in registration order (which is the order modules are imported).
REGISTRY = {}


class Tool:
    __slots__ = ("name", "group", "summary", "params", "handler", "requires_binary")

    def __init__(self, name, group, summary, params, handler, requires_binary):
        self.name = name
        self.group = group
        self.summary = summary
        self.params = params
        self.handler = handler
        self.requires_binary = requires_binary

    def __call__(self, args):
        """Invoke the handler, turning any escaped exception into a clean failure.

        A tool must never take the server down, and a raw traceback in a protocol
        response is useless to the caller. KeyError is special-cased because it is
        almost always a missing required argument.
        """
        try:
            return self.handler(args)
        except KeyError as ex:
            return fail(f"missing required argument: {ex}. This tool reads: "
                        f"{', '.join(self.params)}")
        except FileNotFoundError as ex:
            return fail(f"file not found: {ex}")
        except Exception as ex:                                    # noqa: BLE001
            return fail(f"{type(ex).__name__}: {ex}",
                        traceback=traceback.format_exc(limit=4).splitlines()[-4:])


def tool(name, group, summary, params, requires_binary=False):
    """Register a function as an MCP tool.

    name            the tool name exposed over MCP; see docs/tool-reference.md
    group           domain prefix, used for grouping in help output
    summary         what the model reads to decide whether to call this. Say what it
                    does AND why it exists, especially when it works around a
                    verified Inkscape defect.
    params          space-separated parameter names this tool reads
    requires_binary True when the tool cannot work without an Inkscape binary
    """
    param_list = tuple(params.split()) if isinstance(params, str) else tuple(params)

    def register(fn):
        if name in REGISTRY:
            raise ValueError(f"duplicate tool name: {name}")
        REGISTRY[name] = Tool(name, group, summary.strip(), param_list, fn,
                              requires_binary)
        return fn

    return register


def get(name):
    return REGISTRY.get(name)


def groups():
    """Tool names bucketed by group, for help and documentation output."""
    out = {}
    for t in REGISTRY.values():
        out.setdefault(t.group, []).append(t.name)
    return out
