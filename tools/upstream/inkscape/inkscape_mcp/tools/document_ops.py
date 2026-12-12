"""Document structure: layers, gradients, pages, nodes, fonts, canvas.

Inkscape's 24 layer-* actions are all window-scoped, so none of this is reachable
headlessly through the action table. It is all plain SVG, done directly on the XML.
The one exception is canvas fit-to-drawing, which prefers a real Inkscape action
because only Inkscape knows the true bounds of a curve.
"""

from ._base import INKSCAPE, engine, fail, ok, requires, run_actions, tool

DOCX = engine("document")
CANVAS = engine("canvas")



@tool("document_edit", group="document",
      params="input_path output_path area operation label layer_id object_ids object_id visible locked opacity position stops colors apply_to rows cols new_id index x y width height ratio units margin query limit",
      summary=
        "Document structure. area: layers | gradient | pages | nodes | fonts | canvas. "
        "Layers, gradients (linear/radial/MESH), multi-page, node-level path editing, "
        "font enumeration, and canvas geometry (info, fit-to-drawing, resize, "
        "set-viewbox, set-units). Inkscape's 24 layer-* actions are all window-scoped, so "
        "this is the only headless route.")
def document_edit(a):
    """Layers, gradients (incl. mesh), pages, node editing, fonts.
    None of these has a headless Inkscape action; all are plain SVG."""
    if DOCX is None:
        return fail("document module unavailable")
    area = a.get("area", "")
    if area == "layers":
        return DOCX.layers(a["input_path"], a.get("output_path"),
                           operation=a.get("operation", "list"),
                           label=a.get("label"), layer_id=a.get("layer_id"),
                           object_ids=a.get("object_ids"), visible=a.get("visible"),
                           locked=a.get("locked"), opacity=a.get("opacity"),
                           position=a.get("position"))
    if area == "gradient":
        return DOCX.gradient(a["input_path"], a["output_path"],
                             kind=a.get("kind", "linear"), stops=a.get("stops"),
                             grad_id=a.get("new_id"), object_ids=a.get("object_ids"),
                             apply_to=a.get("apply_to", "fill"),
                             colors=a.get("colors"),
                             rows=a.get("rows", 2), cols=a.get("cols", 2))
    if area == "pages":
        return DOCX.pages(a["input_path"], a.get("output_path"),
                          operation=a.get("operation", "list"),
                          x=a.get("x", 0), y=a.get("y", 0),
                          width=a.get("width", 210), height=a.get("height", 297),
                          label=a.get("label"), index=a.get("index"))
    if area == "nodes":
        return DOCX.nodes(a["input_path"], a.get("output_path"),
                          object_id=a.get("object_id"),
                          operation=a.get("operation", "list"),
                          index=a.get("index"), x=a.get("x"), y=a.get("y"),
                          ratio=a.get("ratio", 0.5))
    if area == "fonts":
        return DOCX.fonts(a.get("query"), a.get("limit", 60))
    if area == "canvas":
        if CANVAS is None:
            return fail("canvas module unavailable")
        return CANVAS.canvas(a["input_path"], a.get("output_path"),
                             operation=a.get("operation", "info"),
                             width=a.get("width"), height=a.get("height"),
                             units=a.get("units", "px"), margin=a.get("margin", 0.0),
                             x=a.get("x"), y=a.get("y"),
                             run_actions=run_actions if INKSCAPE else None)
    return fail("area must be one of: layers, gradient, pages, nodes, fonts, canvas")


# ─────────────────────────── v2 tools ───────────────────────────
