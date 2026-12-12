"""Direct SVG document surgery for the things Inkscape has no action for.

G3 — Tiled Clones (Edit > Clone > Create Tiled Clones): no action exists at all.
G4 — edit-duplicate / edit-paste-in-place: not registered as actions either.

Both are trivial at the XML level, which is what Inkscape does internally anyway:
a clone is a <use xlink:href="#id">, a duplicate is a copied node with a fresh id.
"""
import copy
import math
import xml.etree.ElementTree as ET

SVG = "http://www.w3.org/2000/svg"
XLINK = "http://www.w3.org/1999/xlink"
NS = "{%s}" % SVG


def _register():
    ET.register_namespace("", SVG)
    ET.register_namespace("xlink", XLINK)


def _find(root, oid):
    for el in root.iter():
        if el.get("id") == oid:
            return el
    return None


def _parent_of(root, el):
    for p in root.iter():
        for c in list(p):
            if c is el:
                return p
    return None


def _bbox_hint(el):
    """Cheap size hint so tiling has a sensible default spacing."""
    try:
        if el.tag == NS + "rect":
            return float(el.get("width", 0)), float(el.get("height", 0))
        if el.tag == NS + "circle":
            r = float(el.get("r", 0))
            return 2 * r, 2 * r
        if el.tag == NS + "ellipse":
            return 2 * float(el.get("rx", 0)), 2 * float(el.get("ry", 0))
    except (TypeError, ValueError):
        pass
    return None


def duplicate(input_path, output_path, object_ids, dx=0.0, dy=0.0, times=1,
              suffix="_copy"):
    """edit-duplicate, optionally offset and repeated. Deep-copies the node."""
    _register()
    tree = ET.parse(input_path)
    root = tree.getroot()
    made = []
    for oid in object_ids:
        el = _find(root, oid)
        if el is None:
            return {"success": False, "error": f"no object with id '{oid}'"}
        parent = _parent_of(root, el) or root
        for k in range(1, int(times) + 1):
            clone = copy.deepcopy(el)
            new_id = f"{oid}{suffix}{k if times > 1 else ''}"
            clone.set("id", new_id)
            if dx or dy:
                base = clone.get("transform", "")
                clone.set("transform",
                          (base + " " if base else "") +
                          f"translate({dx * k:.4f},{dy * k:.4f})")
            parent.append(clone)
            made.append(new_id)
    tree.write(output_path, encoding="utf-8", xml_declaration=True)
    return {"success": True, "message": f"duplicated {len(made)} node(s)",
            "output_path": output_path, "new_ids": made}


def tiled_clones(input_path, output_path, object_id, rows=3, cols=3,
                 dx=None, dy=None, shift_x=0.0, shift_y=0.0,
                 scale_step=0.0, rotate_step=0.0, opacity_step=0.0,
                 use_clones=True, keep_original=True):
    """Create Tiled Clones (G3).

    use_clones=True writes <use xlink:href="#id"> so every tile stays linked to the
    original — edit the original and every tile follows, exactly like Inkscape's clones.
    use_clones=False deep-copies instead (independent objects).

    dx / dy default to the object's own width / height when that can be read.
    shift_x / shift_y are per-row / per-column extra offsets (Inkscape's "Shift").
    """
    _register()
    tree = ET.parse(input_path)
    root = tree.getroot()
    el = _find(root, object_id)
    if el is None:
        return {"success": False, "error": f"no object with id '{object_id}'"}
    parent = _parent_of(root, el) or root

    hint = _bbox_hint(el)
    if dx is None:
        dx = (hint[0] * 1.1) if hint else 50.0
    if dy is None:
        dy = (hint[1] * 1.1) if hint else 50.0

    grp = ET.SubElement(parent, NS + "g")
    grp.set("id", f"{object_id}_tiles")
    n = 0
    for r in range(int(rows)):
        for c in range(int(cols)):
            if r == 0 and c == 0 and keep_original:
                continue
            tx = c * dx + r * shift_x
            ty = r * dy + c * shift_y
            parts = [f"translate({tx:.4f},{ty:.4f})"]
            if rotate_step:
                parts.append(f"rotate({rotate_step * (r * int(cols) + c):.4f})")
            if scale_step:
                s = 1.0 + scale_step * (r * int(cols) + c)
                parts.append(f"scale({s:.4f})")
            if use_clones:
                t = ET.SubElement(grp, NS + "use")
                t.set(f"{{{XLINK}}}href", f"#{object_id}")
                t.set("href", f"#{object_id}")
            else:
                t = copy.deepcopy(el)
                t.set("id", f"{object_id}_t{r}_{c}")
                grp.append(t)
            t.set("transform", " ".join(parts))
            if opacity_step:
                o = max(0.0, 1.0 - opacity_step * (r * int(cols) + c))
                t.set("opacity", f"{o:.3f}")
            n += 1
    tree.write(output_path, encoding="utf-8", xml_declaration=True)
    return {"success": True,
            "message": f"{n} tiles as {'<use> clones' if use_clones else 'copies'} "
                       f"({rows}x{cols}, dx={dx:.2f} dy={dy:.2f})",
            "output_path": output_path, "group_id": grp.get("id"), "tiles": n}


def replace_path_d(input_path, output_path, object_id, new_d, new_id=None,
                   keep_original=False, style_override=None):
    """Write a computed 'd' back into the document as a <path>."""
    _register()
    tree = ET.parse(input_path)
    root = tree.getroot()
    el = _find(root, object_id)
    if el is None:
        return {"success": False, "error": f"no object with id '{object_id}'"}
    parent = _parent_of(root, el) or root

    node = ET.Element(NS + "path")
    node.set("id", new_id or (object_id + "_geo"))
    node.set("d", new_d)
    style = el.get("style")
    if style:
        node.set("style", style)
    for attr in ("fill", "stroke", "stroke-width", "fill-rule", "opacity",
                 "stroke-linejoin", "stroke-linecap", "transform"):
        if el.get(attr) is not None:
            node.set(attr, el.get(attr))
    if style_override:
        node.set("style", style_override)

    idx = list(parent).index(el)
    parent.insert(idx + 1, node)
    if not keep_original:
        parent.remove(el)
    tree.write(output_path, encoding="utf-8", xml_declaration=True)
    return {"success": True, "output_path": output_path, "new_id": node.get("id")}


def read_path(input_path, object_id):
    """Get a path's 'd' plus the style facts Inkscape's offset depends on."""
    tree = ET.parse(input_path)
    root = tree.getroot()
    el = _find(root, object_id)
    if el is None:
        return None, f"no object with id '{object_id}'"
    if el.tag != NS + "path" or not el.get("d"):
        return None, (f"'{object_id}' is <{el.tag.split('}')[-1]}>, not a <path> with a 'd'. "
                      f"Run path_convert kind='object-to-path' first — Inkscape's own "
                      f"inset/outset refuses non-paths too.")
    style = el.get("style") or ""
    props = dict(p.split(":", 1) for p in
                 (s.strip() for s in style.split(";")) if ":" in p)

    def prop(name, default):
        return (props.get(name) or el.get(name) or default)

    return {
        "d": el.get("d"),
        "linejoin": prop("stroke-linejoin", "miter"),
        "miterlimit": float(prop("stroke-miterlimit", 4) or 4),
        "fill_rule": prop("fill-rule", "nonzero"),
    }, None
