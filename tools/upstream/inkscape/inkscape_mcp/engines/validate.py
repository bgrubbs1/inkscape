"""SVG validation and QA checks. Pure standard library, no Inkscape process needed.

FIXED HERE: the reference implementation in the other Inkscape MCP server decides
whether a shape is painted by reading the `fill` and `stroke` XML ATTRIBUTES only:

    if el.get("fill") not in (None, "none") or el.get("stroke") not in (None, "none")

Inkscape writes paint into `style="fill:#3366cc;stroke:#000"`, not into those
attributes. So every SVG that Inkscape itself produced is reported as
"No drawable shapes with stroke or fill detected" -- a false failure on the exact
files this tool exists to check. This module reads style, presentation attributes,
and inherited paint from ancestors, in CSS precedence order.
"""
import os
import re
import xml.etree.ElementTree as ET

SHAPES = ("rect", "path", "circle", "ellipse", "polygon", "polyline", "line",
          "text", "image", "use", "tspan")
LEN_UNIT = re.compile(r"^\s*(-?\d*\.?\d+(?:[eE][-+]?\d+)?)\s*"
                      r"(px|pt|pc|mm|cm|in|em|ex|%)?\s*$")
# Rough px-per-unit at the SVG 96dpi default.
UNIT_PX = {"px": 1.0, "pt": 96 / 72, "pc": 16.0, "mm": 96 / 25.4, "cm": 96 / 2.54,
           "in": 96.0, None: 1.0, "": 1.0}


def _local(tag):
    return tag.split("}")[-1] if "}" in tag else tag


def _style_dict(el):
    out = {}
    for part in (el.get("style") or "").split(";"):
        if ":" in part:
            k, v = part.split(":", 1)
            out[k.strip()] = v.strip()
    return out


def _paint(el, prop, parents):
    """Resolve a paint property the way a renderer does: own style, then own
    presentation attribute, then inherit up the ancestor chain."""
    node = el
    seen = 0
    while node is not None and seen < 64:
        st = _style_dict(node)
        if prop in st:
            return st[prop]
        if node.get(prop) is not None:
            return node.get(prop)
        node = parents.get(node)
        seen += 1
    return None


def _parents(root):
    pm = {}
    for p in root.iter():
        for c in p:
            pm[c] = p
    return pm


def _to_px(raw):
    """Parse an SVG length into px. Returns None for %, em, ex and junk."""
    if not raw:
        return None
    m = LEN_UNIT.match(raw)
    if not m:
        return None
    val, unit = m.group(1), m.group(2)
    if unit in ("%", "em", "ex"):
        return None
    try:
        return float(val) * UNIT_PX.get(unit, 1.0)
    except ValueError:
        return None


def _viewbox_issues(vb):
    if not vb:
        return ["missing viewBox: the SVG will not scale responsively"]
    parts = vb.replace(",", " ").split()
    if len(parts) != 4:
        return [f"viewBox needs 4 numbers, got {len(parts)}: {vb!r}"]
    try:
        _x, _y, w, h = (float(p) for p in parts)
    except ValueError:
        return [f"viewBox has non-numeric values: {vb!r}"]
    out = []
    if w <= 0 or h <= 0:
        out.append(f"viewBox width/height must be positive: {vb!r}")
    return out


def _metrics(path, root):
    parents = _parents(root)
    elements = list(root.iter())
    shapes = [e for e in elements if _local(e.tag) in SHAPES]
    painted, unpainted = [], []
    for el in shapes:
        if _local(el.tag) in ("tspan",):
            continue
        f = _paint(el, "fill", parents)
        s = _paint(el, "stroke", parents)
        # SVG's initial fill is black, so *absent* fill still paints.
        is_painted = (f not in ("none",) if f is not None else True) or \
                     (s is not None and s != "none")
        (painted if is_painted else unpainted).append(el.get("id") or _local(el.tag))
    return {
        "path": os.path.abspath(path),
        "file_size_bytes": os.path.getsize(path),
        "view_box": (root.get("viewBox") or "").strip(),
        "width_attr": root.get("width") or "",
        "height_attr": root.get("height") or "",
        "element_count": len(elements),
        "shape_count": len(shapes),
        "painted_shape_count": len(painted),
        "unpainted_shape_ids": unpainted[:25],
    }


CHECKS = ("validate", "viewbox", "stroke_fill", "size_limits", "audit_web", "audit_pack")


def validate(input_path, operation="validate", max_file_size_mb=10.0,
             max_dimension=16384.0, min_painted_shapes=0, pattern="*.svg"):
    """Run one QA check. `audit_pack` takes a directory instead of a file."""
    if operation not in CHECKS:
        return {"success": False,
                "error": f"unknown check '{operation}'. Use: {', '.join(CHECKS)}"}

    if operation == "audit_pack":
        return _audit_pack(input_path, pattern, max_file_size_mb, max_dimension)

    if not os.path.isfile(input_path):
        return {"success": False, "error": f"file not found: {input_path}"}
    try:
        root = ET.parse(input_path).getroot()
    except ET.ParseError as ex:
        return {"success": False, "error": f"invalid SVG XML: {ex}",
                "issues": [f"XML parse error: {ex}"]}
    if _local(root.tag) != "svg":
        return {"success": False,
                "error": f"root element is <{_local(root.tag)}>, not <svg>"}

    m = _metrics(input_path, root)
    issues = []
    wants = {"validate": ("viewbox", "stroke_fill", "size_limits"),
             "audit_web": ("viewbox", "stroke_fill", "size_limits"),
             "viewbox": ("viewbox",),
             "stroke_fill": ("stroke_fill",),
             "size_limits": ("size_limits",)}[operation]

    if "viewbox" in wants:
        issues += _viewbox_issues(m["view_box"])
        if operation == "audit_web" and (m["width_attr"] or m["height_attr"]):
            if not m["view_box"]:
                issues.append("fixed width/height with no viewBox: will not scale")

    if "stroke_fill" in wants:
        if m["shape_count"] == 0:
            issues.append("no vector shapes found in the document")
        elif m["painted_shape_count"] == 0:
            issues.append("no shape has a visible fill or stroke")
        if min_painted_shapes and m["painted_shape_count"] < min_painted_shapes:
            issues.append(f"only {m['painted_shape_count']} painted shapes, "
                          f"minimum {min_painted_shapes} required")

    if "size_limits" in wants:
        cap = max_file_size_mb * 1024 * 1024
        if m["file_size_bytes"] > cap:
            issues.append(f"file is {m['file_size_bytes'] / 1048576:.2f} MB, "
                          f"over the {max_file_size_mb} MB limit")
        for attr in ("width_attr", "height_attr"):
            px = _to_px(m[attr])
            if px is not None and px > max_dimension:
                issues.append(f"{attr.replace('_attr', '')}={m[attr]} is {px:.0f}px, "
                              f"over the {max_dimension:.0f}px cap")

    good = not issues
    return {"success": good,
            "message": (f"{operation}: passed" if good
                        else f"{operation}: {len(issues)} issue(s)"),
            "operation": operation, "issues": issues, "metrics": m}


def _audit_pack(dir_path, pattern, max_mb, max_dim):
    """Audit a whole directory of SVGs -- icon packs, UI sets, export batches."""
    import fnmatch
    if not os.path.isdir(dir_path):
        return {"success": False, "error": f"not a directory: {dir_path}"}
    files = sorted(f for f in os.listdir(dir_path)
                   if fnmatch.fnmatch(f.lower(), pattern.lower()))
    if not files:
        return {"success": False, "error": f"no files matching {pattern} in {dir_path}"}
    results, failed, boxes = [], [], set()
    for name in files:
        r = validate(os.path.join(dir_path, name), "validate", max_mb, max_dim)
        entry = {"file": name, "passed": r.get("success", False),
                 "issues": r.get("issues", [r.get("error", "")])}
        if r.get("metrics"):
            entry["view_box"] = r["metrics"]["view_box"]
            entry["bytes"] = r["metrics"]["file_size_bytes"]
            boxes.add(r["metrics"]["view_box"])
        results.append(entry)
        if not entry["passed"]:
            failed.append(name)
    pack_issues = []
    if len(boxes) > 1:
        pack_issues.append(f"inconsistent viewBox across the pack ({len(boxes)} "
                           f"distinct): {sorted(boxes)[:6]}. Icons will not align.")
    good = not failed and not pack_issues
    return {"success": good,
            "message": (f"pack audit: {len(files) - len(failed)}/{len(files)} passed"
                        + ("" if good else f", {len(pack_issues)} pack-level issue(s)")),
            "operation": "audit_pack", "directory": os.path.abspath(dir_path),
            "file_count": len(files), "failed_files": failed,
            "pack_issues": pack_issues, "files": results}
