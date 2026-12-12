"""Real SVG optimization, done in Python because Inkscape cannot do it headlessly.

WHY THIS IS NOT AN INKSCAPE ACTION CHAIN
----------------------------------------
The obvious implementation is `--actions=vacuum-defs` (Inkscape's File > Clean Up
Document). Verified on Inkscape 1.4.2 (f4327f4): it is a SILENT NO-OP headlessly.
A document with an unreferenced <linearGradient id="unusedGrad"> still contains that
gradient afterwards, byte-for-byte, in every ordering tried:

    vacuum-defs                                   -> unusedGrad still present
    select-all:all;vacuum-defs                    -> unusedGrad still present
    vacuum-defs;vacuum-defs                       -> unusedGrad still present
    vacuum-defs;export-plain-svg:true             -> unusedGrad still present

The GUI equivalent that *does* work, `document-cleanup`, is window-scoped: it needs a
running Inkscape window and cannot be reached from --actions at all.

For the record, the other Inkscape MCP server calls `file-vacuum-defs` and
`file-cleanup`. Neither action exists in Inkscape 1.4.2 -- the process prints
"could not find action for: file-vacuum-defs" on stderr and then exits 0, so that
server reports a successful optimization that did nothing whatsoever.

So this module does the work itself, on the XML, with the standard library.
"""
import os
import re
import xml.etree.ElementTree as ET

SVG = "http://www.w3.org/2000/svg"
XLINK = "http://www.w3.org/1999/xlink"
INKNS = "http://www.inkscape.org/namespaces/inkscape"
SODI = "http://sodipodi.sourceforge.net/DTD/sodipodi-0.dtd"
NS = "{%s}" % SVG

# Namespaces that carry editor state only and mean nothing to a renderer.
EDITOR_NS = (INKNS, SODI, "http://sodipodi.sourceforge.net/DTD/sodipodi-0.0.dtd",
             "http://www.w3.org/1999/02/22-rdf-syntax-ns#",
             "http://purl.org/dc/elements/1.1/", "http://creativecommons.org/ns#")

# Elements that only ever live inside <defs> and are referenced by id.
DEF_TAGS = ("linearGradient", "radialGradient", "meshgradient", "pattern", "filter",
            "clipPath", "mask", "marker", "symbol", "font", "style", "path", "g",
            "use", "rect", "circle", "ellipse", "polygon", "polyline", "line", "text",
            "image", "meshGradient", "solidColor")

# Containers that are safe to drop when they have no children and no own paint.
EMPTY_DROPPABLE = ("g", "defs", "metadata", "switch")

_NUM = re.compile(r"-?\d*\.?\d+(?:[eE][-+]?\d+)?")
_URL_REF = re.compile(r"url\(\s*#([^)\s]+)\s*\)")
_HREF_REF = re.compile(r"^\s*#(.+?)\s*$")
# Anything that must survive numeric rounding untouched: url(#id), #rrggbb, #id.
_PROTECT = re.compile(r"url\(\s*#[^)]*\)|#[0-9A-Fa-f]{3,8}\b|#[A-Za-z_][\w.:-]*")


def _local(tag):
    return tag.split("}")[-1] if "}" in tag else tag


def _ns_of(tag):
    return tag[1:].split("}")[0] if tag.startswith("{") else ""


def _round_num(text, prec):
    """Round every number in a string to `prec` decimals, dropping trailing zeros.

    Hex colours (#000) and id references (url(#grad1), #layer2) are masked out first.
    Without that, '#000' parses as the number 000 and rounds to '#0' -- a silently
    corrupted colour. That bug was caught by the round-trip test, not by review.
    """
    protected = []

    def stash(m):
        protected.append(m.group(0))
        return f"\x00{len(protected) - 1}\x00"

    masked = _PROTECT.sub(stash, text)

    def sub(m):
        try:
            v = float(m.group(0))
        except ValueError:
            return m.group(0)
        r = round(v, prec)
        if r == int(r) and abs(r) < 1e15:
            return str(int(r))
        s = f"{r:.{prec}f}".rstrip("0").rstrip(".")
        return s or "0"

    out = _NUM.sub(sub, masked)
    return re.sub(r"\x00(\d+)\x00", lambda m: protected[int(m.group(1))], out)


def _collect_referenced_ids(root):
    """Every id actually pointed at, from url(#x), href="#x", and style properties."""
    used = set()
    for el in root.iter():
        for k, v in el.attrib.items():
            if not v:
                continue
            local = _local(k)
            if local == "href":
                m = _HREF_REF.match(v)
                if m:
                    used.add(m.group(1))
            for m in _URL_REF.finditer(v):
                used.add(m.group(1))
        if el.text and "url(#" in el.text:
            for m in _URL_REF.finditer(el.text):
                used.add(m.group(1))
    return used


def _iter_parents(root):
    """Map child -> parent once; ElementTree has no parent pointers."""
    pmap = {}
    for parent in root.iter():
        for child in parent:
            pmap[child] = parent
    return pmap


def _prune_unused_defs(root, keep_ids):
    """Drop def children nothing references. Iterates: removing a gradient can
    orphan the gradient it xlink:href'd, so repeat until the graph settles."""
    removed = []
    for _pass in range(12):
        used = _collect_referenced_ids(root)
        pmap = _iter_parents(root)
        gone = 0
        for defs in [e for e in root.iter() if _local(e.tag) == "defs"]:
            for child in list(defs):
                cid = child.get("id")
                if not cid or cid in used or cid in keep_ids:
                    continue
                if _local(child.tag) not in DEF_TAGS:
                    continue
                defs.remove(child)
                removed.append(cid)
                gone += 1
        del pmap
        if not gone:
            break
    return removed


def _strip_editor_cruft(root, drop_metadata=True):
    """Remove inkscape:/sodipodi:/RDF elements and attributes."""
    n_el = n_at = 0
    pmap = _iter_parents(root)
    for el in list(root.iter()):
        ns = _ns_of(el.tag)
        local = _local(el.tag)
        kill = ns in EDITOR_NS or local in ("namedview", "RDF", "Work", "format", "type")
        if local == "metadata" and drop_metadata:
            kill = True
        if kill and el in pmap:
            pmap[el].remove(el)
            n_el += 1
            continue
        for k in list(el.attrib):
            if _ns_of(k) in EDITOR_NS:
                del el.attrib[k]
                n_at += 1
    return n_el, n_at


def _drop_empty(root):
    """Remove childless <g>/<defs>/<metadata> that paint nothing."""
    removed = 0
    for _pass in range(8):
        pmap = _iter_parents(root)
        gone = 0
        for el in list(root.iter()):
            if el is root or el not in pmap:
                continue
            if _local(el.tag) not in EMPTY_DROPPABLE:
                continue
            if len(el) or (el.text or "").strip():
                continue
            # a <g> carrying a clip/mask/filter still matters even when empty
            if any(a in el.attrib for a in ("clip-path", "mask", "filter")):
                continue
            pmap[el].remove(el)
            removed += 1
            gone += 1
        if not gone:
            break
    return removed


def _round_geometry(root, precision):
    """Round coordinates on shapes, transforms and path data."""
    touched = 0
    geom_attrs = ("x", "y", "width", "height", "cx", "cy", "r", "rx", "ry",
                  "x1", "y1", "x2", "y2", "points", "d", "transform",
                  "stroke-width", "offset", "fx", "fy", "gradientTransform",
                  "viewBox", "stroke-dasharray")
    for el in root.iter():
        for a in geom_attrs:
            v = el.get(a)
            if not v:
                continue
            nv = _round_num(v, precision)
            if nv != v:
                el.set(a, nv)
                touched += 1
        st = el.get("style")
        if st and _NUM.search(st):
            nst = _round_num(st, precision)
            if nst != st:
                el.set("style", nst)
                touched += 1
    return touched


def _strip_default_styles(root):
    """Drop style properties that restate the SVG default."""
    defaults = {"fill-opacity": "1", "stroke-opacity": "1", "opacity": "1",
                "stroke-width": "1", "stroke-linecap": "butt",
                "stroke-linejoin": "miter", "stroke-miterlimit": "4",
                "font-style": "normal", "font-weight": "normal",
                "stroke-dashoffset": "0", "fill-rule": "nonzero",
                "visibility": "visible", "display": "inline",
                "isolation": "auto", "mix-blend-mode": "normal",
                "paint-order": "normal", "stroke-dasharray": "none"}
    dropped = 0
    for el in root.iter():
        st = el.get("style")
        if not st:
            continue
        keep = []
        for part in st.split(";"):
            if ":" not in part:
                continue
            k, v = part.split(":", 1)
            k, v = k.strip(), v.strip()
            if not k:
                continue
            if defaults.get(k) == v:
                dropped += 1
                continue
            keep.append(f"{k}:{v}")
        if keep:
            el.set("style", ";".join(keep))
        else:
            del el.attrib["style"]
            dropped += 1
    return dropped


def _strip_ids(root, keep_ids):
    """Remove ids nothing references. Never touches a referenced or pinned id."""
    used = _collect_referenced_ids(root)
    dropped = 0
    for el in root.iter():
        i = el.get("id")
        if i and i not in used and i not in keep_ids and el is not root:
            del el.attrib["id"]
            dropped += 1
    return dropped


def optimize(input_path, output_path, precision=3, strip_metadata=True,
             prune_defs=True, drop_empty_groups=True, strip_default_style=True,
             strip_unused_ids=False, keep_ids=None, minify=True):
    """Optimize an SVG. Every step is individually switchable and reported.

    Returns before/after byte counts so the caller can see whether it was worth it,
    rather than a bare 'success' that means nothing.
    """
    if not os.path.exists(input_path):
        return {"success": False, "error": f"input file does not exist: {input_path}"}
    before = os.path.getsize(input_path)
    keep = set(keep_ids or [])

    for uri, prefix in ((SVG, ""), (XLINK, "xlink")):
        ET.register_namespace(prefix, uri)
    try:
        tree = ET.parse(input_path)
    except ET.ParseError as ex:
        return {"success": False, "error": f"not valid XML: {ex}"}
    root = tree.getroot()
    if _local(root.tag) != "svg":
        return {"success": False,
                "error": f"root element is <{_local(root.tag)}>, not <svg>"}

    report = {}
    if strip_metadata:
        n_el, n_at = _strip_editor_cruft(root)
        report["editor_elements_removed"] = n_el
        report["editor_attributes_removed"] = n_at
    if prune_defs:
        gone = _prune_unused_defs(root, keep)
        report["unused_defs_removed"] = len(gone)
        report["unused_def_ids"] = gone[:40]
    if drop_empty_groups:
        report["empty_containers_removed"] = _drop_empty(root)
    if strip_default_style:
        report["default_style_props_dropped"] = _strip_default_styles(root)
    if precision is not None and precision >= 0:
        report["numbers_rounded_on_attrs"] = _round_geometry(root, int(precision))
    if strip_unused_ids:
        report["unused_ids_dropped"] = _strip_ids(root, keep)

    out_dir = os.path.dirname(os.path.abspath(output_path))
    if out_dir and not os.path.isdir(out_dir):
        os.makedirs(out_dir, exist_ok=True)
    tree.write(output_path, encoding="utf-8", xml_declaration=True)

    if minify:
        with open(output_path, "r", encoding="utf-8") as fh:
            txt = fh.read()
        txt = re.sub(r">\s+<", "><", txt)
        txt = re.sub(r"<!--.*?-->", "", txt, flags=re.S)
        txt = re.sub(r"\s{2,}", " ", txt)
        with open(output_path, "w", encoding="utf-8") as fh:
            fh.write(txt)

    after = os.path.getsize(output_path)
    saved = before - after
    pct = (saved / before * 100) if before else 0.0
    if saved > 0:
        msg = f"{before} -> {after} bytes ({saved} saved, {pct:.1f}% smaller)"
    elif saved == 0:
        msg = f"{before} bytes, unchanged: nothing left to remove"
    else:
        # Re-serialising an already-minimal file can cost a few bytes of namespace
        # and declaration boilerplate. Say so rather than reporting a negative saving.
        msg = (f"{before} -> {after} bytes ({-saved} LARGER). The input was already "
               f"minimal, and re-serialising costs a little XML declaration and "
               f"namespace boilerplate. Keep the original.")
    return {"success": True,
            "message": msg,
            "output_path": output_path,
            "bytes_before": before, "bytes_after": after,
            "bytes_saved": saved, "percent_saved": round(pct, 2),
            "steps": report,
            "note": ("Done in Python. Inkscape's own vacuum-defs is a verified silent "
                     "no-op headlessly on 1.4.2, and document-cleanup is window-scoped.")}
