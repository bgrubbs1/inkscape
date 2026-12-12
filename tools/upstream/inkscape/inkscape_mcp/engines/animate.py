"""SMIL and CSS animation, applied to objects that already exist in the document.

Inkscape has no animation actions at all -- not app-scoped, not window-scoped. The
whole feature is plain SVG, so it is done here on the XML.

DIFFERENT FROM THE REFERENCE IMPLEMENTATION: the other Inkscape MCP server's
animation tool BUILDS A NEW SVG FROM SCRATCH for each preset -- a hardcoded circle
or rect with the animation attached. It cannot animate a document you already have,
which is the only thing anyone actually wants. Every operation here takes an
existing file and an object id, and animates that object in place.
"""
import copy
import math
import os
import xml.etree.ElementTree as ET

SVG = "http://www.w3.org/2000/svg"
XLINK = "http://www.w3.org/1999/xlink"
NS = "{%s}" % SVG

# cubic-bezier control points, SMIL keySplines syntax
EASING = {
    "linear": None,
    "ease": "0.25 0.1 0.25 1",
    "ease-in": "0.42 0 1 1",
    "ease-out": "0 0 0.58 1",
    "ease-in-out": "0.42 0 0.58 1",
    "bounce": "0.68 -0.55 0.265 1.55",
    "smooth": "0.33 0 0.66 1",
}

TRANSFORM_TYPES = ("translate", "scale", "rotate", "skewX", "skewY")


def _reg():
    ET.register_namespace("", SVG)
    ET.register_namespace("xlink", XLINK)


def _local(tag):
    return tag.split("}")[-1] if "}" in tag else tag


def _find(root, oid):
    for el in root.iter():
        if el.get("id") == oid:
            return el
    return None


def _parents(root):
    pm = {}
    for p in root.iter():
        for c in p:
            pm[c] = p
    return pm


def _bbox_centre(el):
    """Best-effort centre, used as the default rotation origin."""
    t = _local(el.tag)
    try:
        if t == "rect":
            return (float(el.get("x", 0)) + float(el.get("width", 0)) / 2,
                    float(el.get("y", 0)) + float(el.get("height", 0)) / 2)
        if t == "circle":
            return float(el.get("cx", 0)), float(el.get("cy", 0))
        if t == "ellipse":
            return float(el.get("cx", 0)), float(el.get("cy", 0))
    except (TypeError, ValueError):
        pass
    return None


def _timing(node, dur, repeat, begin, freeze, easing, n_values):
    node.set("dur", f"{float(dur)}s")
    node.set("repeatCount", "indefinite" if repeat in (0, "indefinite", None)
             else str(repeat))
    if begin:
        node.set("begin", str(begin))
    if freeze:
        node.set("fill", "freeze")
    spline = EASING.get(easing)
    if spline and n_values >= 2:
        segments = max(1, n_values - 1)
        node.set("calcMode", "spline")
        node.set("keySplines", ";".join([spline] * segments))
        node.set("keyTimes", ";".join(
            f"{i / segments:.4f}".rstrip("0").rstrip(".") or "0"
            for i in range(n_values)))
    return node


def _open(input_path):
    if not os.path.exists(input_path):
        return None, None, {"success": False,
                            "error": f"input file does not exist: {input_path}"}
    _reg()
    try:
        tree = ET.parse(input_path)
    except ET.ParseError as ex:
        return None, None, {"success": False, "error": f"not valid XML: {ex}"}
    return tree, tree.getroot(), None


def _save(tree, output_path, msg, **extra):
    d = os.path.dirname(os.path.abspath(output_path))
    if d and not os.path.isdir(d):
        os.makedirs(d, exist_ok=True)
    tree.write(output_path, encoding="utf-8", xml_declaration=True)
    return {"success": True, "message": msg, "output_path": output_path, **extra}


def _targets(root, object_ids):
    """Resolve ids to elements, or every top-level shape when none were given."""
    if object_ids:
        out = []
        for oid in object_ids:
            el = _find(root, oid)
            if el is None:
                return None, f"no object with id '{oid}'"
            out.append((oid, el))
        return out, None
    out = [(e.get("id"), e) for e in root.iter()
           if _local(e.tag) in ("rect", "circle", "ellipse", "path", "polygon",
                                "text", "g", "image") and e.get("id")]
    if not out:
        return None, ("no object_ids given and no id'd shapes found. "
                      "Run object_query first to list the object ids in this file.")
    return out, None


# ── presets ──────────────────────────────────────────────────────────────────

PRESETS = {
    "pulse":     "scale up and back, forever (attention / heartbeat)",
    "spin":      "continuous 360 rotation about the object centre",
    "fade-in":   "opacity 0 -> 1 once, then hold",
    "fade-out":  "opacity 1 -> 0 once, then hold",
    "blink":     "opacity 1 -> 0 -> 1, forever",
    "bounce":    "vertical hop with an ease-out fall",
    "shake":     "rapid horizontal jitter (error / invalid input)",
    "float":     "slow vertical drift, forever (idle hover)",
    "pop-in":    "scale 0 -> 1.1 -> 1 once (entrance)",
    "swing":     "rotate -15 -> +15 -> -15 about the centre",
    "flash":     "fill brightens once",
    "wipe":      "grow horizontally from zero width",
}


def _apply_preset(el, name, dur, repeat, easing):
    """Attach the SMIL nodes for one preset to `el`. Returns a note or None."""
    c = _bbox_centre(el)
    cx, cy = c if c else (0.0, 0.0)
    origin = f"{cx:g} {cy:g}"

    def anim(attr, values, ease=easing, rep=repeat, freeze=False):
        n = ET.SubElement(el, NS + "animate")
        n.set("attributeName", attr)
        n.set("values", values)
        _timing(n, dur, rep, None, freeze, ease, len(values.split(";")))

    def xform(ttype, values, ease=easing, rep=repeat, additive=True):
        n = ET.SubElement(el, NS + "animateTransform")
        n.set("attributeName", "transform")
        n.set("attributeType", "XML")
        n.set("type", ttype)
        n.set("values", values)
        if additive:
            n.set("additive", "sum")
        _timing(n, dur, rep, None, False, ease, len(values.split(";")))

    if name == "pulse":
        xform("scale", "1;1.15;1")
    elif name == "spin":
        xform("rotate", f"0 {origin};360 {origin}", ease="linear")
    elif name == "fade-in":
        anim("opacity", "0;1", rep=1, freeze=True)
    elif name == "fade-out":
        anim("opacity", "1;0", rep=1, freeze=True)
    elif name == "blink":
        anim("opacity", "1;0;1")
    elif name == "bounce":
        xform("translate", "0 0;0 -24;0 0", ease="bounce")
    elif name == "shake":
        vals = ";".join(f"{6 * math.sin(i * math.pi / 2):.2f} 0" for i in range(9))
        xform("translate", vals, ease="linear")
    elif name == "float":
        xform("translate", "0 0;0 -8;0 0", ease="ease-in-out")
    elif name == "pop-in":
        xform("scale", "0;1.1;1", ease="bounce", rep=1)
    elif name == "swing":
        xform("rotate", f"-15 {origin};15 {origin};-15 {origin}", ease="ease-in-out")
    elif name == "flash":
        anim("fill-opacity", "1;0.35;1", rep=1)
    elif name == "wipe":
        if _local(el.tag) != "rect":
            return "wipe animates the 'width' attribute and only applies to <rect>"
        w = el.get("width", "100")
        anim("width", f"0;{w}", rep=1, freeze=True)
    else:
        return f"unknown preset '{name}'"
    if c is None and name in ("spin", "swing"):
        return (f"rotation origin defaults to 0,0 for <{_local(el.tag)}> because its "
                f"centre cannot be read from attributes. Pass cx/cy to set it.")
    return None


# ── operations ───────────────────────────────────────────────────────────────

def animate(input_path=None, output_path=None, operation="list_presets", object_ids=None,
            preset=None, attribute=None, values=None, from_=None, to=None,
            dur=2.0, repeat=0, begin=None, freeze=False, easing="ease-in-out",
            transform_type="rotate", cx=None, cy=None, path_id=None, path_d=None,
            rotate_along_path=True, css_class=None, keyframes=None):
    """One entry point for every animation operation. See PRESETS for preset names."""
    if operation == "list_presets":
        return {"success": True,
                "message": f"{len(PRESETS)} presets, {len(EASING)} easing curves",
                "presets": PRESETS, "easing": sorted(EASING),
                "transform_types": list(TRANSFORM_TYPES),
                "note": "All operations animate objects in an EXISTING document by id."}

    if not output_path:
        return {"success": False, "error": "output_path is required for this operation"}
    tree, root, err = _open(input_path)
    if err:
        return err

    targets, terr = _targets(root, object_ids)
    if terr and operation != "css":
        return {"success": False, "error": terr}

    notes = []

    if operation == "apply_preset":
        if preset not in PRESETS:
            return {"success": False,
                    "error": f"unknown preset '{preset}'. Use: {', '.join(PRESETS)}"}
        for _oid, el in targets:
            n = _apply_preset(el, preset, dur, repeat, easing)
            if n:
                notes.append(n)
        return _save(tree, output_path,
                     f"preset '{preset}' applied to {len(targets)} object(s)",
                     animated_ids=[o for o, _ in targets], preset=preset,
                     notes=notes or None)

    if operation == "animate":
        if not attribute:
            return {"success": False,
                    "error": "attribute is required (e.g. 'opacity', 'r', 'width')"}
        if not values and (from_ is None or to is None):
            return {"success": False,
                    "error": "give either values='a;b;c' or both from_ and to"}
        vals = values or f"{from_};{to}"
        for _oid, el in targets:
            n = ET.SubElement(el, NS + "animate")
            n.set("attributeName", attribute)
            n.set("values", vals)
            _timing(n, dur, repeat, begin, freeze, easing, len(vals.split(";")))
        return _save(tree, output_path,
                     f"animated '{attribute}' on {len(targets)} object(s)",
                     animated_ids=[o for o, _ in targets], values=vals)

    if operation == "transform":
        if transform_type not in TRANSFORM_TYPES:
            return {"success": False,
                    "error": f"transform_type must be one of: "
                             f"{', '.join(TRANSFORM_TYPES)}"}
        for oid, el in targets:
            if values:
                vals = values
            elif transform_type == "rotate":
                c = _bbox_centre(el)
                ox = cx if cx is not None else (c[0] if c else 0.0)
                oy = cy if cy is not None else (c[1] if c else 0.0)
                vals = f"0 {ox:g} {oy:g};360 {ox:g} {oy:g}"
            elif transform_type == "scale":
                vals = f"{from_ or 1};{to or 1.2}"
            else:
                vals = f"{from_ or '0 0'};{to or '20 0'}"
            n = ET.SubElement(el, NS + "animateTransform")
            n.set("attributeName", "transform")
            n.set("attributeType", "XML")
            n.set("type", transform_type)
            n.set("values", vals)
            n.set("additive", "sum")
            _timing(n, dur, repeat, begin, freeze, easing, len(vals.split(";")))
        return _save(tree, output_path,
                     f"animateTransform type={transform_type} on "
                     f"{len(targets)} object(s)",
                     animated_ids=[o for o, _ in targets])

    if operation == "motion":
        d = path_d
        if not d and path_id:
            pel = _find(root, path_id)
            if pel is None:
                return {"success": False, "error": f"no object with id '{path_id}'"}
            d = pel.get("d")
            if not d:
                return {"success": False,
                        "error": (f"'{path_id}' is <{_local(pel.tag)}> with no 'd'. "
                                  f"Run path_convert kind='object-to-path' on it first.")}
        if not d:
            return {"success": False,
                    "error": "give path_id (a <path> in the document) or path_d"}
        for _oid, el in targets:
            n = ET.SubElement(el, NS + "animateMotion")
            n.set("path", d)
            if rotate_along_path:
                n.set("rotate", "auto")
            _timing(n, dur, repeat, begin, freeze, easing, 2)
        return _save(tree, output_path,
                     f"motion along path on {len(targets)} object(s)",
                     animated_ids=[o for o, _ in targets],
                     path_source=path_id or "inline path_d")

    if operation == "color":
        if not values and (from_ is None or to is None):
            return {"success": False,
                    "error": "give values='#f00;#00f' or both from_ and to"}
        vals = values or f"{from_};{to}"
        attr = attribute if attribute in ("fill", "stroke") else "fill"
        for _oid, el in targets:
            n = ET.SubElement(el, NS + "animate")
            n.set("attributeName", attr)
            n.set("values", vals)
            _timing(n, dur, repeat, begin, freeze, easing, len(vals.split(";")))
            # A style= fill overrides the animated presentation attribute, so lift it.
            st = el.get("style") or ""
            if f"{attr}:" in st:
                kept = ";".join(p for p in st.split(";")
                                if p.strip() and not p.strip().startswith(attr + ":"))
                if kept:
                    el.set("style", kept)
                else:
                    del el.attrib["style"]
                notes.append(f"removed '{attr}' from style= on {el.get('id')} so the "
                             f"animation is not overridden by the inline style")
        return _save(tree, output_path,
                     f"animated {attr} colour on {len(targets)} object(s)",
                     animated_ids=[o for o, _ in targets], notes=notes or None)

    if operation == "css":
        if not keyframes:
            return {"success": False,
                    "error": ("keyframes is required, e.g. "
                              "'0% {opacity:0} 100% {opacity:1}'")}
        cls = css_class or "ink-anim"
        rep = "infinite" if repeat in (0, "indefinite", None) else str(repeat)
        css = (f"@keyframes {cls}-kf {{ {keyframes} }}\n"
               f".{cls} {{ animation: {cls}-kf {float(dur)}s "
               f"{easing if easing != 'linear' else 'linear'} {rep}; }}")
        defs = None
        for e in root.iter():
            if _local(e.tag) == "defs":
                defs = e
                break
        if defs is None:
            defs = ET.Element(NS + "defs")
            root.insert(0, defs)
        style_el = ET.SubElement(defs, NS + "style")
        style_el.set("type", "text/css")
        style_el.text = css
        applied = []
        for oid, el in (targets or []):
            existing = el.get("class")
            el.set("class", f"{existing} {cls}".strip() if existing else cls)
            applied.append(oid)
        return _save(tree, output_path,
                     f"CSS keyframes '{cls}-kf' injected, class applied to "
                     f"{len(applied)} object(s)",
                     animated_ids=applied, css_class=cls, css=css)

    return {"success": False,
            "error": ("operation must be one of: list_presets, apply_preset, animate, "
                      "transform, motion, color, css")}
