"""Document-level features Inkscape has no headless action for.

R3/R4 from the audit: layers, gradients, mesh gradients, pages, fonts, node editing.
None of these are blocked by Inkscape — they are plain SVG — but nothing exposed them.

Layers  : Inkscape layers ARE <g inkscape:groupmode="layer" inkscape:label="...">.
          The 24 layer-* actions are window-scoped, so this is the only headless route.
Pages   : Inkscape 1.2+ multipage is <inkscape:page> inside <sodipodi:namedview>.
Nodes   : no Inkscape action exists at all; edit the 'd' directly.
"""
import math
import re
import xml.etree.ElementTree as ET

SVG = "http://www.w3.org/2000/svg"
INK = "http://www.inkscape.org/namespaces/inkscape"
SODI = "http://sodipodi.sourceforge.net/DTD/sodipodi-0.dtd"
XLINK = "http://www.w3.org/1999/xlink"
NS = "{%s}" % SVG


def _reg():
    ET.register_namespace("", SVG)
    ET.register_namespace("inkscape", INK)
    ET.register_namespace("sodipodi", SODI)
    ET.register_namespace("xlink", XLINK)


def _find(root, oid):
    for el in root.iter():
        if el.get("id") == oid:
            return el
    return None


def _defs(root):
    d = root.find(NS + "defs")
    if d is None:
        d = ET.Element(NS + "defs")
        root.insert(0, d)
    return d


# ─────────────────────────── layers ───────────────────────────

def layers(input_path, output_path=None, operation="list", label=None, layer_id=None,
           object_ids=None, visible=None, locked=None, opacity=None, position=None):
    _reg()
    tree = ET.parse(input_path)
    root = tree.getroot()

    def is_layer(el):
        return el.tag == NS + "g" and el.get(f"{{{INK}}}groupmode") == "layer"

    found = [el for el in root.iter() if is_layer(el)]

    if operation == "list":
        return {"success": True, "message": f"{len(found)} layers",
                "layers": [{"id": el.get("id"),
                            "label": el.get(f"{{{INK}}}label"),
                            "visible": "display:none" not in (el.get("style") or ""),
                            "locked": el.get(f"{{{SODI}}}insensitive") == "true",
                            "children": len(list(el))} for el in found]}

    if operation == "create":
        g = ET.SubElement(root, NS + "g")
        g.set("id", layer_id or f"layer{len(found) + 1}")
        g.set(f"{{{INK}}}groupmode", "layer")
        g.set(f"{{{INK}}}label", label or g.get("id"))
        if position is not None and 0 <= int(position) < len(list(root)):
            root.remove(g)
            root.insert(int(position), g)
        for oid in (object_ids or []):
            el = _find(root, oid)
            if el is not None:
                for p in root.iter():
                    if el in list(p):
                        p.remove(el)
                        break
                g.append(el)
        tree.write(output_path, encoding="utf-8", xml_declaration=True)
        return {"success": True, "message": f"layer '{g.get(f'{{{INK}}}label')}' created "
                                            f"with {len(list(g))} object(s)",
                "output_path": output_path, "layer_id": g.get("id")}

    target = _find(root, layer_id) if layer_id else None
    if target is None and label:
        target = next((el for el in found if el.get(f"{{{INK}}}label") == label), None)
    if target is None:
        return {"success": False, "error": "layer not found; use operation='list'"}

    if operation == "modify":
        if label:
            target.set(f"{{{INK}}}label", label)
        st = target.get("style") or ""
        if visible is not None:
            st = re.sub(r"display\s*:\s*[^;]+;?", "", st)
            if not visible:
                st = (st + ";" if st and not st.endswith(";") else st) + "display:none"
        if opacity is not None:
            st = re.sub(r"(?<!-)opacity\s*:\s*[^;]+;?", "", st)
            st = (st + ";" if st and not st.endswith(";") else st) + f"opacity:{opacity}"
        target.set("style", st.strip(";"))
        if locked is not None:
            if locked:
                target.set(f"{{{SODI}}}insensitive", "true")
            else:
                target.attrib.pop(f"{{{SODI}}}insensitive", None)
        tree.write(output_path, encoding="utf-8", xml_declaration=True)
        return {"success": True, "message": "layer updated", "output_path": output_path}

    if operation == "move_objects":
        n = 0
        for oid in (object_ids or []):
            el = _find(root, oid)
            if el is None or el is target:
                continue
            for p in root.iter():
                if el in list(p):
                    p.remove(el)
                    break
            target.append(el)
            n += 1
        tree.write(output_path, encoding="utf-8", xml_declaration=True)
        return {"success": True, "message": f"moved {n} object(s) into the layer",
                "output_path": output_path}

    if operation == "delete":
        for p in root.iter():
            if target in list(p):
                p.remove(target)
                break
        tree.write(output_path, encoding="utf-8", xml_declaration=True)
        return {"success": True, "message": "layer deleted", "output_path": output_path}

    return {"success": False, "error": "operation must be list|create|modify|"
                                       "move_objects|delete"}


# ─────────────────────────── gradients ───────────────────────────

def gradient(input_path, output_path, kind="linear", stops=None, grad_id=None,
             object_ids=None, x1=0, y1=0, x2=1, y2=0, cx=.5, cy=.5, r=.5,
             fx=None, fy=None, apply_to="fill", rows=2, cols=2, colors=None):
    """Create a linear, radial or mesh gradient and apply it."""
    _reg()
    tree = ET.parse(input_path)
    root = tree.getroot()
    gid = grad_id or f"grad_{kind}"
    defs = _defs(root)
    for old in list(defs):
        if old.get("id") == gid:
            defs.remove(old)

    if kind == "mesh":
        # SVG 2 <meshgradient>, which Inkscape 1.x supports (SPMeshGradient)
        cols_ = colors or ["#ff7a59", "#ffd166", "#4fd1c5", "#5a7dff"]
        g = ET.SubElement(defs, NS + "meshgradient")
        g.set("id", gid)
        g.set("gradientUnits", "objectBoundingBox")
        g.set("x", "0")
        g.set("y", "0")
        for r_ in range(int(rows)):
            row = ET.SubElement(g, NS + "meshrow")
            for c_ in range(int(cols)):
                patch = ET.SubElement(row, NS + "meshpatch")
                dw = 1.0 / cols
                dh = 1.0 / rows
                sides = [(dw, 0), (0, dh), (-dw, 0), (0, -dh)]
                for k, (sx, sy) in enumerate(sides):
                    st = ET.SubElement(patch, NS + "stop")
                    st.set("path", f"l {sx:.4f},{sy:.4f}")
                    if r_ == 0 or k < 3:
                        st.set("stop-color", cols_[(r_ * int(cols) + c_ + k) % len(cols_)])
    else:
        tag = "linearGradient" if kind == "linear" else "radialGradient"
        g = ET.SubElement(defs, NS + tag)
        g.set("id", gid)
        if kind == "linear":
            for k, v in (("x1", x1), ("y1", y1), ("x2", x2), ("y2", y2)):
                g.set(k, str(v))
        else:
            for k, v in (("cx", cx), ("cy", cy), ("r", r)):
                g.set(k, str(v))
            if fx is not None:
                g.set("fx", str(fx))
            if fy is not None:
                g.set("fy", str(fy))
        for off, col, *rest in (stops or [[0, "#ffffff"], [1, "#000000"]]):
            st = ET.SubElement(g, NS + "stop")
            st.set("offset", str(off))
            st.set("stop-color", col)
            if rest:
                st.set("stop-opacity", str(rest[0]))

    n = 0
    targets = [_find(root, o) for o in (object_ids or [])] if object_ids else \
        [el for el in list(root) if el.tag.split("}")[-1]
         not in ("defs", "namedview", "metadata")]
    for el in targets:
        if el is None:
            continue
        style = el.get("style") or ""
        style = re.sub(rf"(?<!-){apply_to}\s*:\s*[^;]+;?", "", style).strip(";")
        el.set("style", (style + ";" if style else "") + f"{apply_to}:url(#{gid})")
        el.attrib.pop(apply_to, None)
        n += 1
    tree.write(output_path, encoding="utf-8", xml_declaration=True)
    return {"success": True,
            "message": f"{kind} gradient '{gid}' applied to {n} object(s)",
            "output_path": output_path, "gradient_id": gid}


# ─────────────────────────── pages ───────────────────────────

def pages(input_path, output_path=None, operation="list", x=0, y=0,
          width=210, height=297, label=None, index=None):
    """Inkscape 1.2+ multipage: <inkscape:page> inside <sodipodi:namedview>."""
    _reg()
    tree = ET.parse(input_path)
    root = tree.getroot()
    nv = root.find(f"{{{SODI}}}namedview")
    if nv is None:
        nv = ET.SubElement(root, f"{{{SODI}}}namedview")
        nv.set("id", "namedview1")
    ps = nv.findall(f"{{{INK}}}page")

    if operation == "list":
        return {"success": True,
                "message": f"{len(ps)} explicit pages (0 means the single default page)",
                "pages": [{"id": p.get("id"), "label": p.get(f"{{{INK}}}label"),
                           "x": p.get("x"), "y": p.get("y"),
                           "width": p.get("width"), "height": p.get("height")}
                          for p in ps]}
    if operation == "add":
        p = ET.SubElement(nv, f"{{{INK}}}page")
        p.set("id", f"page{len(ps) + 1}")
        for k, v in (("x", x), ("y", y), ("width", width), ("height", height)):
            p.set(k, str(v))
        if label:
            p.set(f"{{{INK}}}label", label)
        tree.write(output_path, encoding="utf-8", xml_declaration=True)
        return {"success": True, "message": f"page {len(ps) + 1} added",
                "output_path": output_path, "page_id": p.get("id")}
    if operation == "delete" and index is not None and 0 <= int(index) < len(ps):
        nv.remove(ps[int(index)])
        tree.write(output_path, encoding="utf-8", xml_declaration=True)
        return {"success": True, "message": f"page {index} deleted",
                "output_path": output_path}
    return {"success": False, "error": "operation must be list|add|delete"}


# ─────────────────────────── nodes ───────────────────────────

_CMD = re.compile(r"[MmLlHhVvCcSsQqTtAaZz]")


def nodes(input_path, output_path=None, object_id=None, operation="list",
          index=None, x=None, y=None, ratio=0.5):
    """Node-level path editing. Inkscape registers NO action for this at all."""
    _reg()
    tree = ET.parse(input_path)
    root = tree.getroot()
    el = _find(root, object_id) if object_id else None
    if el is None or not el.get("d"):
        return {"success": False,
                "error": f"'{object_id}' is not a <path> with a 'd' attribute"}
    from .geometry import parse_path, to_d
    subs = parse_path(el.get("d"))
    flat = [p for sp in subs for p in sp]

    if operation == "list":
        return {"success": True, "message": f"{len(flat)} nodes in {len(subs)} subpath(s)",
                "subpaths": [len(sp) for sp in subs],
                "nodes": [{"i": i, "x": round(p[0], 3), "y": round(p[1], 3)}
                          for i, p in enumerate(flat[:400])]}

    if index is None:
        return {"success": False, "error": "index is required"}
    i = int(index)
    run = 0
    for sp in subs:
        if run <= i < run + len(sp):
            k = i - run
            if operation == "move":
                sp[k] = (float(x), float(y))
            elif operation == "delete":
                if len(sp) <= 3:
                    return {"success": False,
                            "error": "a subpath needs at least 3 nodes"}
                sp.pop(k)
            elif operation == "insert":
                nk = min(k + 1, len(sp) - 1)
                a, b = sp[k], sp[nk]
                sp.insert(k + 1, (a[0] + (b[0] - a[0]) * ratio,
                                  a[1] + (b[1] - a[1]) * ratio))
            else:
                return {"success": False,
                        "error": "operation must be list|move|insert|delete"}
            break
        run += len(sp)
    else:
        return {"success": False, "error": f"index {i} out of range (0..{len(flat)-1})"}

    el.set("d", to_d(subs, close=True))
    tree.write(output_path, encoding="utf-8", xml_declaration=True)
    return {"success": True, "message": f"node {i} {operation}d",
            "output_path": output_path,
            "nodes_now": sum(len(sp) for sp in subs)}


# ─────────────────────────── fonts ───────────────────────────

def fonts(query=None, limit=60):
    """Enumerate installed fonts. Inkscape has no action for this."""
    out = []
    try:
        import matplotlib.font_manager as fm
        seen = set()
        for path in fm.findSystemFonts():
            try:
                name = fm.FontProperties(fname=path).get_name()
            except Exception:
                continue
            if name and name not in seen:
                seen.add(name)
                out.append(name)
    except ImportError:
        import glob
        import os
        for d in (r"C:\Windows\Fonts", "/usr/share/fonts",
                  os.path.expanduser("~/.fonts")):
            for f in glob.glob(os.path.join(d, "**", "*.tt*"), recursive=True):
                out.append(os.path.splitext(os.path.basename(f))[0])
    out = sorted(set(out))
    if query:
        q = query.lower()
        out = [f for f in out if q in f.lower()]
    return {"success": True, "message": f"{len(out)} font families",
            "fonts": out[:limit]}
