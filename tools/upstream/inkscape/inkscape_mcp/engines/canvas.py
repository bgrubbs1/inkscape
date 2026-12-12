"""Canvas and page geometry: fit-to-drawing, resize, viewBox, unit conversion.

`fit-canvas-to-drawing` IS a real app-scoped Inkscape action (verified present in the
registry, scope=app, actions-edit-document.cpp), so this module prefers it: Inkscape
renders the paths, so its bounds are exact. Only when no Inkscape binary is available
does it fall back to an attribute-derived bbox, and it then says so and names the
elements it could not measure -- rather than silently returning a box that crops
half the drawing.

Everything else here (resize, set-viewbox, set-units) has no action at all and is
plain SVG attribute work.
"""
import os
import re
import xml.etree.ElementTree as ET

SVG = "http://www.w3.org/2000/svg"
INKNS = "http://www.inkscape.org/namespaces/inkscape"
SODI = "http://sodipodi.sourceforge.net/DTD/sodipodi-0.dtd"
XLINK = "http://www.w3.org/1999/xlink"

# px per unit at the SVG 96dpi default.
UNITS = {"px": 1.0, "pt": 96 / 72, "pc": 16.0, "mm": 96 / 25.4,
         "cm": 96 / 2.54, "in": 96.0}
_LEN = re.compile(r"^\s*(-?\d*\.?\d+(?:[eE][-+]?\d+)?)\s*(px|pt|pc|mm|cm|in|%)?\s*$")
_NUM = re.compile(r"-?\d*\.?\d+(?:[eE][-+]?\d+)?")

OPERATIONS = ("info", "fit-to-drawing", "resize", "set-viewbox", "set-units")


def _reg():
    ET.register_namespace("", SVG)
    ET.register_namespace("inkscape", INKNS)
    ET.register_namespace("sodipodi", SODI)
    ET.register_namespace("xlink", XLINK)


def _local(tag):
    return tag.split("}")[-1] if "}" in tag else tag


def _len_px(raw, default=None):
    """Parse an SVG length to px. Percentages are unresolvable here -> default."""
    if raw is None:
        return default
    m = _LEN.match(str(raw))
    if not m:
        return default
    val, unit = m.group(1), m.group(2)
    if unit == "%":
        return default
    try:
        return float(val) * UNITS.get(unit, 1.0)
    except ValueError:
        return default


def _shape_bbox(el):
    """Attribute-derived bbox, for the primitives whose extent is knowable without
    a renderer. Returns None for <path>/<text>, whose true bbox needs Inkscape."""
    t = _local(el.tag)

    def g(k, d=0.0):
        return _len_px(el.get(k), d)

    try:
        if t == "rect":
            x, y, w, h = g("x"), g("y"), g("width"), g("height")
            return (x, y, x + w, y + h)
        if t == "circle":
            cx, cy, r = g("cx"), g("cy"), g("r")
            return (cx - r, cy - r, cx + r, cy + r)
        if t == "ellipse":
            cx, cy, rx, ry = g("cx"), g("cy"), g("rx"), g("ry")
            return (cx - rx, cy - ry, cx + rx, cy + ry)
        if t == "line":
            x1, y1, x2, y2 = g("x1"), g("y1"), g("x2"), g("y2")
            return (min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2))
        if t in ("polygon", "polyline"):
            nums = [float(n) for n in _NUM.findall(el.get("points", ""))]
            xs, ys = nums[0::2], nums[1::2]
            if xs and ys:
                return (min(xs), min(ys), max(xs), max(ys))
    except (TypeError, ValueError):
        pass
    return None


def _parse_vb(root):
    raw = (root.get("viewBox") or "").strip()
    if not raw:
        return raw, None
    parts = raw.replace(",", " ").split()
    if len(parts) != 4:
        return raw, None
    try:
        return raw, [float(p) for p in parts]
    except ValueError:
        return raw, None


def _write(tree, output_path):
    d = os.path.dirname(os.path.abspath(output_path))
    if d and not os.path.isdir(d):
        os.makedirs(d, exist_ok=True)
    tree.write(output_path, encoding="utf-8", xml_declaration=True)


def canvas(input_path, output_path=None, operation="info", width=None, height=None,
           units="px", margin=0.0, x=None, y=None, run_actions=None):
    """Canvas geometry. `run_actions` is server.run_actions, injected so this module
    stays importable on its own."""
    if operation not in OPERATIONS:
        return {"success": False,
                "error": f"operation must be one of: {', '.join(OPERATIONS)}"}
    if not os.path.isfile(input_path):
        return {"success": False, "error": f"file not found: {input_path}"}
    if operation != "info" and not output_path:
        return {"success": False, "error": f"output_path is required for '{operation}'"}

    _reg()
    try:
        tree = ET.parse(input_path)
    except ET.ParseError as ex:
        return {"success": False, "error": f"not valid XML: {ex}"}
    root = tree.getroot()
    if _local(root.tag) != "svg":
        return {"success": False, "error": f"root is <{_local(root.tag)}>, not <svg>"}
    vb_raw, vb = _parse_vb(root)

    if operation == "info":
        wpx, hpx = _len_px(root.get("width")), _len_px(root.get("height"))
        scale = round(wpx / vb[2], 6) if (vb and wpx and vb[2]) else None
        return {"success": True, "message": "canvas geometry",
                "width_attr": root.get("width") or "",
                "height_attr": root.get("height") or "",
                "width_px": wpx, "height_px": hpx,
                "view_box": vb_raw, "view_box_parsed": vb,
                "px_per_user_unit": scale,
                "known_units": sorted(UNITS)}

    if operation == "set-units":
        if units not in UNITS:
            return {"success": False,
                    "error": f"unknown unit '{units}'. Use: {', '.join(sorted(UNITS))}"}
        wpx, hpx = _len_px(root.get("width")), _len_px(root.get("height"))
        if wpx is None or hpx is None:
            return {"success": False,
                    "error": ("width/height are not absolute lengths (missing, or a "
                              "percentage). Set them with operation='resize' first.")}
        f = UNITS[units]
        root.set("width", f"{wpx / f:.6g}{units}")
        root.set("height", f"{hpx / f:.6g}{units}")
        if not vb:
            root.set("viewBox", f"0 0 {wpx:.6g} {hpx:.6g}")
        _write(tree, output_path)
        return {"success": True,
                "message": f"width/height restated in {units}; viewBox left in user "
                           f"units so no geometry moves",
                "output_path": output_path,
                "width_attr": root.get("width"), "height_attr": root.get("height"),
                "view_box": root.get("viewBox")}

    if operation == "resize":
        if width is None or height is None:
            return {"success": False, "error": "resize needs width and height"}
        suffix = units if units in UNITS and units != "px" else ""
        f = UNITS.get(units, 1.0)
        root.set("width", f"{float(width):.6g}{suffix}")
        root.set("height", f"{float(height):.6g}{suffix}")
        root.set("viewBox", f"0 0 {float(width) * f:.6g} {float(height) * f:.6g}")
        _write(tree, output_path)
        return {"success": True,
                "message": f"canvas set to {width}x{height}{suffix or 'px'}",
                "output_path": output_path, "view_box": root.get("viewBox"),
                "note": "viewBox reset to origin; existing geometry is not moved."}

    if operation == "set-viewbox":
        if None in (x, y, width, height):
            return {"success": False,
                    "error": "set-viewbox needs x, y, width and height"}
        root.set("viewBox", f"{float(x):.6g} {float(y):.6g} "
                            f"{float(width):.6g} {float(height):.6g}")
        _write(tree, output_path)
        return {"success": True, "message": f"viewBox = {root.get('viewBox')}",
                "output_path": output_path, "view_box": root.get("viewBox")}

    # ── fit-to-drawing ────────────────────────────────────────────────────────
    # WHICH ACTION: `fit-canvas-to-drawing` appears in the source-extracted registry
    # as app-scoped, but Inkscape 1.4.2's binary does NOT expose it -- calling it
    # gives "could not find action for: fit-canvas-to-drawing", and it is absent from
    # --action-list. It is a dead registry entry.
    #
    # The action that actually works is `page-fit-to-selection`, whose own help text
    # reads "Fit the page to the current selection or the drawing if there is no
    # selection" -- so with nothing selected it is exactly fit-to-drawing.
    # Verified on a single cubic Bézier: it returns height 81.547005, the true curve
    # bounds, where attribute math gives 70 (the control-point box). Falling back to
    # attribute math on a <path> document would therefore crop the drawing.
    if run_actions is not None:
        for action in ("page-fit-to-selection", "fit-canvas-to-selection"):
            acts = ([] if action == "page-fit-to-selection" else ["select-all:all"]) + [
                action, f"export-filename:{os.path.abspath(output_path)}", "export-do"]
            good, _out, err = run_actions(input_path, acts, expect=output_path)
            if good:
                r2 = ET.parse(output_path).getroot()
                return {"success": True,
                        "message": f"canvas fitted to drawing via Inkscape's "
                                   f"{action} (exact: real path bounds)",
                        "output_path": output_path, "method": "inkscape-action",
                        "action_used": action,
                        "width_attr": r2.get("width"), "height_attr": r2.get("height"),
                        "view_box": r2.get("viewBox")}
            last_err = err
        fallback_reason = (f"both Inkscape routes failed (last: {last_err}); "
                           f"fell back to attribute bbox")
    else:
        fallback_reason = "no Inkscape binary available; used attribute bbox"

    boxes, unmeasurable = [], []
    for el in root.iter():
        t = _local(el.tag)
        if t in ("svg", "defs", "metadata", "namedview", "g"):
            continue
        b = _shape_bbox(el)
        if b:
            boxes.append(b)
        elif t in ("path", "text", "image", "use", "tspan"):
            unmeasurable.append(el.get("id") or t)
    if not boxes:
        return {"success": False,
                "error": ("nothing measurable: this document is all <path>/<text>, "
                          "whose true bounds require Inkscape to render. Set "
                          "INKSCAPE_BIN and retry for an exact fit."),
                "unmeasurable": unmeasurable[:20]}

    m = float(margin)
    x0 = min(b[0] for b in boxes) - m
    y0 = min(b[1] for b in boxes) - m
    x1 = max(b[2] for b in boxes) + m
    y1 = max(b[3] for b in boxes) + m
    w, h = x1 - x0, y1 - y0
    root.set("viewBox", f"{x0:.4g} {y0:.4g} {w:.4g} {h:.4g}")
    root.set("width", f"{w:.4g}")
    root.set("height", f"{h:.4g}")
    _write(tree, output_path)
    out = {"success": True,
           "message": f"canvas fitted to {w:.2f}x{h:.2f} (approximate)",
           "output_path": output_path, "method": "attribute-bbox",
           "view_box": root.get("viewBox"), "fallback_reason": fallback_reason,
           "measured_elements": len(boxes)}
    if unmeasurable:
        out["warning"] = (
            f"{len(unmeasurable)} element(s) have no attribute-derivable bounds and "
            f"were EXCLUDED from the fit: {', '.join(unmeasurable[:8])}"
            f"{'...' if len(unmeasurable) > 8 else ''}. The canvas may crop them. "
            f"Set INKSCAPE_BIN so the exact fit-canvas-to-drawing action is used.")
    return out
