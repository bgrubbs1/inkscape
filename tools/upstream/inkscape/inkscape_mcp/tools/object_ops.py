"""Operations on objects in the document: move, style, arrange, clone, compose.

Transform, style and arrange are action chains. Clones and preset filters are Python:
Inkscape registers no action for tiled clones at all, and the 212 preset filters live
in a shared filter library rather than the action table.
"""

import os
import subprocess

from ._base import (CRASHERS, INKSCAPE, engine, export_tail, fail, ok, requires,
                    run_actions, select, tool)

DOC = engine("svgdoc")
FILTMOD = engine("filters")



@tool("object_transform", group="object",
      params="input_path output_path kind value object_ids select_all",
      summary=
        "Move, scale, rotate, grow and flip objects. Real geometry, headless.")
def object_transform(a):
    kind = a.get("kind")
    m = {"translate": ("transform-translate", "s"), "scale": ("transform-scale", "d"),
         "rotate": ("transform-rotate", "d"), "grow": ("transform-grow", "d"),
         "remove": ("transform-remove", None),
         "flip-h": ("object-flip-horizontal", None), "flip-v": ("object-flip-vertical", None),
         "rotate90cw": ("object-rotate-90-cw", None), "rotate90ccw": ("object-rotate-90-ccw", None)}
    if kind not in m:
        return fail(f"unknown kind. Use: {', '.join(m)}")
    act, needs = m[kind]
    val = a.get("value")
    action = f"{act}:{val}" if needs else act
    acts = [select(a.get("object_ids"), a.get("select_all", not a.get("object_ids"))), action] \
        + export_tail(a["output_path"])
    good, _o, e = run_actions(a["input_path"], acts, expect=a["output_path"])
    return ok(f"{kind} applied", output_path=a["output_path"],
              action_chain=";".join(acts)) if good else fail(e)


@tool("object_style", group="object",
      params="input_path output_path kind name value object_ids select_all",
      summary=
        "Set ANY XML attribute or CSS property on a selection (object-set-attribute / "
        "object-set-property). No other Inkscape MCP server exposes this.")
def object_style(a):
    """object-set-attribute / object-set-property - not exposed by any other Inkscape MCP."""
    which = a.get("kind", "property")
    act = "object-set-property" if which == "property" else "object-set-attribute"
    name, value = a["name"], a["value"]
    acts = [select(a.get("object_ids"), a.get("select_all", False)),
            f"{act}:{name},{value}"] + export_tail(a["output_path"])
    good, _o, e = run_actions(a["input_path"], acts, expect=a["output_path"])
    return ok(f"set {which} {name}={value}", output_path=a["output_path"]) if good else fail(e)


@tool("object_arrange", group="object",
      params="input_path output_path kind value object_ids select_all",
      summary=
        "Align, distribute, remove overlaps, and raise/lower in the stacking order.")
def object_arrange(a):
    kind = a.get("kind")
    m = {"align": "object-align", "distribute": "object-distribute",
         "remove-overlaps": "object-remove-overlaps", "rearrange": "object-rearrange"}
    if kind not in m:
        return fail(f"unknown kind. Use: {', '.join(m)}")
    acts = [select(a.get("object_ids"), a.get("select_all", not a.get("object_ids"))),
            f"{m[kind]}:{a['value']}"] + export_tail(a["output_path"])
    good, _o, e = run_actions(a["input_path"], acts, expect=a["output_path"])
    return ok(f"{kind} {a['value']}", output_path=a["output_path"]) if good else fail(e)


@tool("object_clone", group="object",
      params="input_path output_path operation object_id rows cols dx dy cx cy new_id keep_source",
      summary=
        "Tiled clones as real <use> links (like Inkscape's own), and duplicate. Neither "
        "exists as an Inkscape action at all.")
def object_clone(a):
    """Tiled clones and duplicate - neither exists as an Inkscape action."""
    if DOC is None:
        return fail("svgdoc module unavailable")
    op = a.get("operation", "tile")
    if op == "duplicate":
        return DOC.duplicate(a["input_path"], a["output_path"],
                             a.get("object_ids") or [a.get("object_id")],
                             dx=float(a.get("dx", 0)), dy=float(a.get("dy", 0)),
                             times=int(a.get("times", 1)))
    if op == "tile":
        return DOC.tiled_clones(
            a["input_path"], a["output_path"],
            a.get("object_id") or (a.get("object_ids") or [None])[0],
            rows=int(a.get("rows", 3)), cols=int(a.get("cols", 3)),
            dx=a.get("dx"), dy=a.get("dy"),
            shift_x=float(a.get("shift_x", 0)), shift_y=float(a.get("shift_y", 0)),
            scale_step=float(a.get("scale_step", 0)),
            rotate_step=float(a.get("rotate_step", 0)),
            opacity_step=float(a.get("opacity_step", 0)),
            use_clones=a.get("use_clones", True),
            keep_original=a.get("keep_original", True))
    return fail("operation must be 'tile' or 'duplicate'")



ART_EFFECTS = {
    "sketch":        ("hand-drawn pencil look: overlapping trembling strokes + tangents",
                      dict(nbiter_approxstrokes=5, parallel_offset=5.0, strokelength=100.0,
                           strokelength_rdm=.3, strokeoverlap=.3, strokeoverlap_rdm=.3,
                           ends_tolerance=.1, tremble_size=5.0, tremble_frequency=1.0,
                           nbtangents=5, tgtscale=10.0, tgtlength=100.0, seed=7)),
    "rough_hatches": ("hatch fill with alternating front/back stroke thickness",
                      dict(hatch_dist=12.0, dist_rdm=75.0, growth=0.0, angle=45.0,
                           front_thickness=1.0, back_thickness=.25, stroke_width_top=1.0,
                           top_edge_variation=0.0, fat_output=True, seed=11)),
    "spiro":         ("REAL Spiro - Levien's curvature-continuous solver, ported from "
                      "the libspiro copy Inkscape vendors (spiro.cpp)",
                      dict(force_smooth=True, corner_angle=140.0, simplify_to=0,
                           fallback_tension=1.0)),
    "bspline":       ("uniform cubic B-spline (exact)",
                      dict(uniform=False, steps=2, weight=33.3333)),
    "dynastroke":    ("calligraphic nib: width from the angle between nib and travel",
                      dict(width=25.0, roundness=.2, angle=45.0, growfor=100.0,
                           fadefor=100.0, round_ends=False, modulo_pi=False)),
    "lattice":       ("warp through a control grid (lattice2)",
                      dict(rows=3, cols=3, amount=.18, horizontal_mirror=False,
                           vertical_mirror=False, seed=5)),
    "knot":          ("break the under-strand at every self-crossing -> woven knot",
                      dict(interruption_width=14.0, both=False, inverse_width=False)),
    "vonkoch":       ("recursive fractal: replace each segment with the generator",
                      dict(nbgenerations=1, drawall=True)),
}


@tool("object_filter", group="object",
      params="input_path output_path operation name object_ids select_all tweaks query limit",
      summary=
        "Inkscape's 212 PRESET FILTERS - the whole Filters menu: bevels, metal, jelly, "
        "glass, textures, shadows, glows, distortion. operation: list | menus | apply.")
def object_filter(a):
    """The 212 preset filters from Inkscape's Filters menu - bevels, metal, jelly,
    glass, textures, glows. Plain SVG <filter> defs, so fully headless."""
    if FILTMOD is None or not FILTMOD.LIB:
        return fail("filters.svg not found; set INKSCAPE_FILTERS")
    op = a.get("operation", "list")
    cat = FILTMOD.catalogue()
    if op == "menus":
        m = FILTMOD.menus()
        return ok(f"{len(m)} filter categories",
                  categories={k: len(v) for k, v in m.items()}, total=len(cat))
    if op == "list":
        q = (a.get("query") or "").lower()
        rows = [{"id": r["id"], "name": r["name"], "menu": r["menu"],
                 "primitives": r["n_primitives"], "about": r["tooltip"][:80]}
                for r in cat.values()
                if not q or q in r["name"].lower() or q in r["menu"].lower()
                or q in r["tooltip"].lower()]
        rows.sort(key=lambda r: (r["menu"], r["name"]))
        return ok(f"{len(rows)} filters", library=FILTMOD.LIB, total=len(cat),
                  filters=rows[:a.get("limit", 80)])
    if op == "apply":
        return FILTMOD.apply_filter(a.get("target", ""), a["input_path"],
                                    a["output_path"], a.get("object_ids"),
                                    a.get("new_id"), a.get("tweaks"))
    if op == "tweaks":
        fid = FILTMOD.resolve(a.get("target", ""))
        if not fid or isinstance(fid, list):
            return fail(f"'{a.get('target')}' did not resolve to one filter")
        return ok(f"knobs available on {cat[fid]['name']}",
                  filter=cat[fid]["name"], tweakable=FILTMOD.tweakables(fid))
    return fail("operation must be one of: list, menus, tweaks, apply")


@tool("object_compose", group="object",
      params="input_path output_path kind object_ids object_id target value new_id keep_source select_all",
      summary=
        "Compose objects: text on path, flow text into a shape, clones, clip and mask "
        "(including Power Clip), group/ungroup, trace bitmap, fill-between-paths.")
def object_compose(a):
    """Text / clone / clip / trace - all app-scoped, none exposed by the other MCPs."""
    kind = a.get("kind", "")
    simple = {
        "text-on-path": "text-put-on-path",
        "text-off-path": "text-remove-from-path",
        "text-flow-into": "text-flow-into-frame",
        "text-flow-around": "text-flow-subtract-frame",
        "text-unflow": "text-unflow",
        "text-to-glyphs": "text-convert-to-glyphs",
        "text-to-regular": "text-convert-to-regular",
        "text-unkern": "text-unkern",
        "clone": "clone",
        "clone-unlink": "clone-unlink",
        "clone-unlink-deep": "clone-unlink-recursively",
        "clone-original-lpe": "clone-link-lpe",
        "clip": "object-set-clip",
        "clip-inverse": "object-set-inverse-clip",
        "clip-release": "object-release-clip",
        "mask": "object-set-mask",
        "mask-inverse": "object-set-inverse-mask",
        "mask-release": "object-release-mask",
        "group": "selection-group",
        "ungroup": "selection-ungroup",
        "corners-lpe": "object-add-corners-lpe",
        "fill-between": "path-fill-between-paths",
    }
    if simple.get(kind) in CRASHERS:
        return fail(CRASHERS[simple[kind]], known_inkscape_bug=True)
    if kind == "trace":
        # Format from actions-object.cpp: exactly 7 comma-separated values —
        # {scans},{smooth},{stack},{remove_background},{speckles},{smooth_corners},{optimize}
        v = a.get("value") or "4,true,false,true,2,1.0,0.2"
        if len(v.split(",")) != 7:
            return fail("object-trace needs EXACTLY 7 comma-separated values: "
                        "{scans},{smooth true|false},{stack true|false},"
                        "{remove_background true|false},{speckles},{smooth_corners},{optimize}. "
                        "Default that works: '4,true,false,true,2,1.0,0.2'")
        act = f"object-trace:{v}"
    elif kind in simple:
        act = simple[kind]
    else:
        return fail(f"unknown kind. Use: trace, {', '.join(sorted(simple))}")
    acts = [select(a.get("object_ids"), a.get("select_all", not a.get("object_ids"))),
            act] + export_tail(a["output_path"])
    good, _o, e = run_actions(a["input_path"], acts, expect=a["output_path"])
    return ok(f"{kind} applied", output_path=a["output_path"],
              action_chain=";".join(acts)) if good else fail(e,
                                                             action_chain=";".join(acts))


@tool("object_query", group="object",
      params="input_path object_ids force_full",
      summary=
        "Real bounding boxes for every object, via Inkscape's --query-all. Use this to "
        "discover the object ids in a document before acting on them.")
def object_query(a):
    """Geometry read-back via --query-all."""
    if not INKSCAPE:
        return fail("Inkscape not found")
    r = subprocess.run([INKSCAPE, "--query-all", os.path.abspath(a["input_path"])],
                       capture_output=True, text=True, timeout=120,
                       encoding="utf-8", errors="replace")
    rows = []
    for line in (r.stdout or "").splitlines():
        parts = line.strip().split(",")
        if len(parts) == 5:
            rows.append({"id": parts[0], "x": float(parts[1]), "y": float(parts[2]),
                         "width": float(parts[3]), "height": float(parts[4])})
    want = a.get("object_ids")
    if want:
        rows = [x for x in rows if x["id"] in want]
    return ok(f"{len(rows)} objects", objects=rows[:a.get("limit", 200)])
