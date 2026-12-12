"""Inkscape's 212 preset filters — the whole Filters menu, usable headlessly.

Inkscape ships share/inkscape/filters/filters.svg: a library of 212 ready-made <filter>
definitions (Bevels, Blurs, Textures, Materials, Overlays, Shadows and Glows, Distort...).
They are plain SVG, so they can be copied into any document and referenced with
filter="url(#id)". No GUI, no extension, no D-Bus.

This is the single biggest design capability that neither existing Inkscape MCP exposed.
"""
import copy
import os
import re
import xml.etree.ElementTree as ET

SVG = "http://www.w3.org/2000/svg"
INK = "http://www.inkscape.org/namespaces/inkscape"
NS = "{%s}" % SVG

CANDIDATES = [
    r"C:\Program Files\Inkscape\share\inkscape\filters\filters.svg",
    r"C:\Program Files (x86)\Inkscape\share\inkscape\filters\filters.svg",
    "/usr/share/inkscape/filters/filters.svg",
    "/usr/local/share/inkscape/filters/filters.svg",
]


def find_library():
    env = os.environ.get("INKSCAPE_FILTERS")
    if env and os.path.exists(env):
        return env
    for p in CANDIDATES:
        if os.path.exists(p):
            return p
    return None


LIB = find_library()
_CACHE = None


def _label(el):
    """Inkscape stores 'Name / Menu / Tooltip' across inkscape:label + menu attrs."""
    lab = menu = tip = ""
    for k, v in el.attrib.items():
        kk = k.split("}")[-1]
        if kk == "label":
            lab = v
        elif kk == "menu":
            menu = v
        elif kk in ("menu-tooltip", "menu_tooltip"):
            tip = v
    return lab, menu, tip


def catalogue():
    global _CACHE
    if _CACHE is not None:
        return _CACHE
    out = {}
    if LIB:
        try:
            root = ET.parse(LIB).getroot()
            for f in root.iter(NS + "filter"):
                fid = f.get("id")
                if not fid:
                    continue
                lab, menu, tip = _label(f)
                prims = [c.tag.split("}")[-1] for c in f]
                out[fid] = {"id": fid, "name": lab or fid, "menu": menu,
                            "tooltip": tip, "primitives": prims,
                            "n_primitives": len(prims)}
        except ET.ParseError:
            pass
    _CACHE = out
    return out


def menus():
    m = {}
    for r in catalogue().values():
        m.setdefault(r["menu"] or "(none)", []).append(r["name"])
    return {k: sorted(v) for k, v in sorted(m.items())}


def resolve(target):
    cat = catalogue()
    if target in cat:
        return target
    t = target.strip().lower()
    for fid, r in cat.items():
        if r["name"].strip().lower() == t:
            return fid
    hits = [fid for fid, r in cat.items() if t in r["name"].lower()]
    return hits[0] if len(hits) == 1 else (hits if hits else None)


def _raw_filter(fid):
    """Pull one <filter> element (plus anything in the library it references)."""
    root = ET.parse(LIB).getroot()
    for f in root.iter(NS + "filter"):
        if f.get("id") == fid:
            return copy.deepcopy(f)
    return None


TWEAKABLE = {
    "blur":      ("feGaussianBlur", "stdDeviation"),
    "elevation": ("feDistantLight", "elevation"),
    "azimuth":   ("feDistantLight", "azimuth"),
    "surface":   ("feDiffuseLighting", "surfaceScale"),
    "specular":  ("feSpecularLighting", "specularConstant"),
    "exponent":  ("feSpecularLighting", "specularExponent"),
    "scale":     ("feDisplacementMap", "scale"),
    "frequency": ("feTurbulence", "baseFrequency"),
    "octaves":   ("feTurbulence", "numOctaves"),
    "seed":      ("feTurbulence", "seed"),
    "dx":        ("feOffset", "dx"),
    "dy":        ("feOffset", "dy"),
    "slope":     ("feFuncA", "slope"),
}


def tweakables(fid):
    """Which of the knobs above this preset actually has."""
    node = _raw_filter(fid)
    if node is None:
        return {}
    have = {}
    for key, (tag, attr) in TWEAKABLE.items():
        for c in node.iter():
            if c.tag.split("}")[-1] == tag and c.get(attr) is not None:
                have[key] = {"primitive": tag, "attribute": attr,
                             "current": c.get(attr)}
                break
    return have


def _apply_tweaks(node, tweaks):
    applied = {}
    for key, val in (tweaks or {}).items():
        spec = TWEAKABLE.get(key)
        if not spec:
            continue
        tag, attr = spec
        for c in node.iter():
            if c.tag.split("}")[-1] == tag and c.get(attr) is not None:
                c.set(attr, str(val))
                applied[key] = f"{tag}/@{attr}={val}"
                break
    return applied


def apply_filter(target, input_path, output_path, object_ids=None, new_id=None,
                 tweaks=None):
    """Copy the preset into the document's <defs> and point objects at it."""
    if not LIB:
        return {"success": False,
                "error": "filters.svg not found; set INKSCAPE_FILTERS to its path"}
    fid = resolve(target)
    if fid is None:
        return {"success": False, "error": f"no filter matching '{target}'",
                "hint": "use operation='list' or 'menus'"}
    if isinstance(fid, list):
        return {"success": False,
                "error": f"'{target}' is ambiguous, matches {len(fid)}",
                "candidates": [catalogue()[i]["name"] for i in fid[:12]]}

    node = _raw_filter(fid)
    if node is None:
        return {"success": False, "error": f"filter {fid} vanished from the library"}
    applied_tweaks = _apply_tweaks(node, tweaks)

    ET.register_namespace("", SVG)
    ET.register_namespace("inkscape", INK)
    tree = ET.parse(input_path)
    root = tree.getroot()

    use_id = new_id or f"preset_{fid}"
    node.set("id", use_id)
    # a filter that clips its own output looks wrong on odd-sized art
    if node.get("x") is None:
        node.set("x", "-0.25")
        node.set("y", "-0.25")
        node.set("width", "1.5")
        node.set("height", "1.5")

    defs = root.find(NS + "defs")
    if defs is None:
        defs = ET.Element(NS + "defs")
        root.insert(0, defs)
    for old in list(defs):
        if old.get("id") == use_id:
            defs.remove(old)
    defs.append(node)

    targets, n = [], 0
    if object_ids:
        wanted = set(object_ids)
        for el in root.iter():
            if el.get("id") in wanted and el.tag.startswith(NS) \
                    and el.tag.split("}")[-1] not in ("filter", "defs", "svg"):
                targets.append(el)
    else:
        for el in list(root):
            if el.tag.split("}")[-1] not in ("defs", "namedview", "metadata", "filter"):
                targets.append(el)

    for el in targets:
        style = el.get("style") or ""
        style = re.sub(r"filter\s*:\s*[^;]+;?", "", style).strip()
        el.set("style", (style + ";" if style and not style.endswith(";") else style)
               + f"filter:url(#{use_id})")
        el.attrib.pop("filter", None)
        n += 1

    if n == 0:
        return {"success": False, "error": "no target objects matched",
                "hint": "pass object_ids, or leave empty to filter every top-level element"}

    tree.write(output_path, encoding="utf-8", xml_declaration=True)
    r = catalogue()[fid]
    return {"success": True,
            "message": f"applied '{r['name']}' ({r['menu']}) to {n} object(s)",
            "output_path": output_path, "filter_id": use_id,
            "primitives": r["primitives"], "objects_filtered": n,
            "tweaks_applied": applied_tweaks or None,
            "tweakable": sorted(TWEAKABLE) if not applied_tweaks else None}
