"""Document analysis: statistics, structure, dimensions, and a quality score.

The reference implementation's "quality" operation runs two checks (file size and
object count) and computes `score = 10 - len(issues)`, so any document under a few
hundred KB scores 10/10 regardless of what is wrong with it. This one runs eleven
weighted checks and explains every deduction, so the score is actionable.

Standard library only; no Inkscape process is started.
"""
import os
import re
import xml.etree.ElementTree as ET
from collections import Counter

SVG = "http://www.w3.org/2000/svg"
INKNS = "http://www.inkscape.org/namespaces/inkscape"
SHAPES = ("rect", "path", "circle", "ellipse", "polygon", "polyline", "line")
_NUMS = re.compile(r"-?\d*\.?\d+(?:[eE][-+]?\d+)?")
_CMDS = re.compile(r"[MmLlHhVvCcSsQqTtAaZz]")


def _local(tag):
    return tag.split("}")[-1] if "}" in tag else tag


def _parents(root):
    pm = {}
    for p in root.iter():
        for c in p:
            pm[c] = p
    return pm


def _open(input_path):
    if not os.path.isfile(input_path):
        return None, {"success": False, "error": f"file not found: {input_path}"}
    try:
        root = ET.parse(input_path).getroot()
    except ET.ParseError as ex:
        return None, {"success": False, "error": f"invalid SVG XML: {ex}"}
    if _local(root.tag) != "svg":
        return None, {"success": False,
                      "error": f"root is <{_local(root.tag)}>, not <svg>"}
    return root, None


def _path_nodes(d):
    """Count drawing commands in a path 'd'. Cheap proxy for node count."""
    return len(_CMDS.findall(d or ""))


def _stats(input_path, root):
    tags = Counter(_local(e.tag) for e in root.iter())
    shapes = [e for e in root.iter() if _local(e.tag) in SHAPES]
    paths = [e for e in root.iter() if _local(e.tag) == "path"]
    total_nodes = sum(_path_nodes(p.get("d")) for p in paths)
    groups = [e for e in root.iter() if _local(e.tag) == "g"]
    layers = [g for g in groups
              if g.get(f"{{{INKNS}}}groupmode") == "layer"]
    defs_children = sum(len(e) for e in root.iter() if _local(e.tag) == "defs")
    texts = [e for e in root.iter() if _local(e.tag) == "text"]
    images = [e for e in root.iter() if _local(e.tag) == "image"]
    embedded = sum(1 for i in images
                   for k, v in i.attrib.items()
                   if _local(k) == "href" and v.startswith("data:"))
    filters = [e for e in root.iter() if _local(e.tag) == "filter"]
    clips = [e for e in root.iter() if _local(e.tag) == "clipPath"]
    grads = [e for e in root.iter()
             if _local(e.tag) in ("linearGradient", "radialGradient", "meshgradient")]
    return {
        "file_size_bytes": os.path.getsize(input_path),
        "file_size_kb": round(os.path.getsize(input_path) / 1024, 1),
        "element_count": sum(tags.values()),
        "shape_count": len(shapes),
        "path_count": len(paths),
        "total_path_nodes": total_nodes,
        "avg_nodes_per_path": round(total_nodes / len(paths), 1) if paths else 0,
        "group_count": len(groups),
        "layer_count": len(layers),
        "text_count": len(texts),
        "image_count": len(images),
        "embedded_image_count": embedded,
        "gradient_count": len(grads),
        "filter_count": len(filters),
        "clip_path_count": len(clips),
        "defs_child_count": defs_children,
        "tag_histogram": dict(tags.most_common(25)),
    }


def _dimensions(root):
    vb = (root.get("viewBox") or "").strip()
    parsed = None
    if vb:
        parts = vb.replace(",", " ").split()
        if len(parts) == 4:
            try:
                parsed = [float(p) for p in parts]
            except ValueError:
                parsed = None
    out = {"width_attr": root.get("width") or "", "height_attr": root.get("height") or "",
           "view_box": vb, "view_box_parsed": parsed}
    if parsed:
        out["aspect_ratio"] = round(parsed[2] / parsed[3], 4) if parsed[3] else None
        out["view_box_width"] = parsed[2]
        out["view_box_height"] = parsed[3]
    return out


def _structure(root, max_depth=6, max_children=40):
    """A readable tree of the document, depth-limited so it stays printable."""
    def node(el, depth):
        d = {"tag": _local(el.tag)}
        if el.get("id"):
            d["id"] = el.get("id")
        lab = el.get(f"{{{INKNS}}}label")
        if lab:
            d["label"] = lab
        if el.get(f"{{{INKNS}}}groupmode") == "layer":
            d["is_layer"] = True
        kids = list(el)
        if kids:
            d["child_count"] = len(kids)
            if depth < max_depth:
                d["children"] = [node(k, depth + 1) for k in kids[:max_children]]
                if len(kids) > max_children:
                    d["truncated"] = len(kids) - max_children
            else:
                d["depth_limited"] = True
        return d

    depth_seen = [0]

    def measure(el, depth):
        depth_seen[0] = max(depth_seen[0], depth)
        for k in el:
            measure(k, depth + 1)

    measure(root, 0)
    return {"tree": node(root, 0), "max_nesting_depth": depth_seen[0]}


def _unused_def_ids(root):
    """Ids inside <defs> that nothing in the document references.

    Shares the reference collector with optimize.py so the report and the fix
    always agree about what is dead.
    """
    try:
        from .optimize import _collect_referenced_ids, DEF_TAGS
    except ImportError:
        return []
    used = _collect_referenced_ids(root)
    dead = []
    for defs in (e for e in root.iter() if _local(e.tag) == "defs"):
        for child in defs:
            cid = child.get("id")
            if cid and cid not in used and _local(child.tag) in DEF_TAGS:
                dead.append(cid)
    return dead


def _quality(input_path, root, stats, dims):
    """Eleven weighted checks. Each deduction says what to do about it."""
    issues = []
    score = 100

    def hit(points, text, fix):
        nonlocal score
        score -= points
        issues.append({"severity": "high" if points >= 15 else
                                   "medium" if points >= 8 else "low",
                       "cost": points, "issue": text, "fix": fix})

    if not dims["view_box"]:
        hit(20, "no viewBox", "document_edit area='canvas' operation='fit-to-drawing' "
                              "sets width/height/viewBox together")
    elif dims.get("view_box_parsed") and (dims["view_box_parsed"][2] <= 0 or
                                          dims["view_box_parsed"][3] <= 0):
        hit(20, f"viewBox has non-positive size: {dims['view_box']}",
            "recompute the canvas with document_edit area='canvas'")

    kb = stats["file_size_kb"]
    if kb > 2048:
        hit(18, f"very large file ({kb:.0f} KB)", "svg_optimize, and check for "
                                                  "embedded raster images")
    elif kb > 500:
        hit(9, f"large file ({kb:.0f} KB)", "run svg_optimize")
    elif kb > 150:
        hit(3, f"moderately large file ({kb:.0f} KB)", "svg_optimize may help")

    if stats["embedded_image_count"]:
        hit(12, f"{stats['embedded_image_count']} base64-embedded raster image(s)",
            "embedded rasters defeat the point of vector output; link them or "
            "trace them with object_compose operation='trace'")

    if stats["avg_nodes_per_path"] > 250:
        hit(12, f"paths average {stats['avg_nodes_per_path']} nodes",
            "path_convert kind='simplify' reduces node count")
    elif stats["avg_nodes_per_path"] > 100:
        hit(5, f"paths average {stats['avg_nodes_per_path']} nodes",
            "consider path_convert kind='simplify'")

    if stats["shape_count"] > 3000:
        hit(10, f"{stats['shape_count']} shapes", "path_boolean operation='union' on "
                                                  "shapes that can be merged")
    elif stats["shape_count"] > 800:
        hit(4, f"{stats['shape_count']} shapes", "consider merging shapes")

    if stats["element_count"] and stats["shape_count"] == 0:
        hit(20, "no drawable shapes at all",
            "the document renders blank; check the source pipeline")

    struct = _structure(root, max_depth=64)
    if struct["max_nesting_depth"] > 14:
        hit(8, f"deeply nested ({struct['max_nesting_depth']} levels)",
            "flatten with path_convert kind='flatten' or ungroup")

    if stats["text_count"]:
        hit(4, f"{stats['text_count']} live <text> element(s)",
            "text renders differently without the font installed; "
            "path_convert kind='object-to-path' outlines it for distribution")

    if stats["filter_count"] > 12:
        hit(6, f"{stats['filter_count']} filters",
            "SVG filters are slow to rasterise; flatten what you can")

    ns_cruft = sum(1 for e in root.iter()
                   for k in e.attrib if k.startswith(f"{{{INKNS}}}"))
    if ns_cruft > 30:
        hit(5, f"{ns_cruft} inkscape:* editor attributes",
            "svg_optimize strip_metadata=true removes them")

    dead = _unused_def_ids(root)
    if dead:
        hit(min(12, 2 + len(dead)),
            f"{len(dead)} unreferenced entr{'y' if len(dead) == 1 else 'ies'} in "
            f"<defs>: {', '.join(dead[:6])}{'...' if len(dead) > 6 else ''}",
            "svg_optimize prune_defs=true removes them (Inkscape's own vacuum-defs "
            "is a verified silent no-op headlessly on 1.4.2)")

    score = max(0, min(100, score))
    grade = ("A" if score >= 90 else "B" if score >= 75 else "C" if score >= 60
             else "D" if score >= 40 else "F")
    return {"score": score, "grade": grade,
            "issue_count": len(issues),
            "issues": sorted(issues, key=lambda i: -i["cost"])}


OPERATIONS = ("statistics", "structure", "dimensions", "quality", "full")


def analyze(input_path, operation="full", max_depth=6):
    if operation not in OPERATIONS:
        return {"success": False,
                "error": f"unknown operation '{operation}'. Use: {', '.join(OPERATIONS)}"}
    root, err = _open(input_path)
    if err:
        return err

    if operation == "statistics":
        return {"success": True, "message": "document statistics",
                "statistics": _stats(input_path, root)}
    if operation == "dimensions":
        return {"success": True, "message": "document dimensions",
                "dimensions": _dimensions(root)}
    if operation == "structure":
        s = _structure(root, max_depth=max_depth)
        return {"success": True,
                "message": f"structure, max nesting depth {s['max_nesting_depth']}",
                **s}

    stats = _stats(input_path, root)
    dims = _dimensions(root)
    q = _quality(input_path, root, stats, dims)
    if operation == "quality":
        return {"success": True,
                "message": f"quality {q['score']}/100 (grade {q['grade']}), "
                           f"{q['issue_count']} issue(s)",
                "quality": q}
    return {"success": True,
            "message": f"quality {q['score']}/100 (grade {q['grade']}) | "
                       f"{stats['shape_count']} shapes, {stats['file_size_kb']} KB",
            "statistics": stats, "dimensions": dims, "quality": q,
            "structure": _structure(root, max_depth=max_depth)}
