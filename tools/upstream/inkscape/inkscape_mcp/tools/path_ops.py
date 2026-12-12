"""Path-level operations: booleans, conversion, generated geometry, effects.

Booleans and conversion are Inkscape action chains. Geometry (offset, fillet,
powerstroke, radial repeat) and the live path effects are computed in Python, because
Inkscape exposes no headless action for them -- the parameters and defaults were read
out of Inkscape's own lpe-*.cpp so the results match the GUI.
"""

import os
import tempfile

from ._base import (engine, export_tail, fail, ok, requires, run_actions,
                    select, tool)

GEO = engine("geometry")
DOC = engine("svgdoc")
ART = engine("artistic")


# Live path effect defaults, read out of Inkscape's own lpe-*.cpp so the results
# match what the GUI produces. Inkscape exposes no headless action for any of them.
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

BOOL_OPS = {
    "union": "path-union",
    "difference": "path-difference",
    "intersection": "path-intersection",
    "exclusion": "path-exclusion",
    "division": "path-division",
    "cut": "path-cut",
}



@tool("path_boolean", group="path",
      params="input_path output_path operation object_ids select_all",
      summary=
        "Boolean path ops: union, difference, intersection, exclusion, division, cut. "
        "Uses the correct path-* action names, inserts object-to-path automatically "
        "(booleans silently no-op on <rect>/<circle> without it), and chains pairwise for "
        "more than two objects (Inkscape only combines two at a time).")
def path_boolean(a):
    op = a.get("operation", "").lower()
    if op not in BOOL_OPS:
        return fail(f"unknown boolean '{op}'. Use: {', '.join(BOOL_OPS)}")
    src, dst = a["input_path"], a["output_path"]
    ids = a.get("object_ids") or []
    if len(ids) < 2 and not a.get("select_all"):
        return fail("give at least two object_ids (or select_all:true)")

    # Inkscape booleans take exactly TWO objects -> chain pairs.
    if len(ids) > 2:
        tmpdir = tempfile.mkdtemp(prefix="inkscape_mcp_server_")
        cur = src
        steps = []
        try:
            for i, other in enumerate(ids[1:], 1):
                nxt = dst if i == len(ids) - 1 else os.path.join(tmpdir, f"s{i}.svg")
                acts = [select([ids[0], other]), "object-to-path", BOOL_OPS[op]] + export_tail(nxt)
                good, _o, e = run_actions(cur, acts, expect=nxt)
                if not good:
                    return fail(f"step {i} ({ids[0]} - {other}) failed: {e}", steps=steps)
                steps.append(f"{ids[0]} {op} {other}")
                cur = nxt
        finally:
            pass
        return ok(f"{op} chained over {len(ids)} objects (Inkscape only does 2 at a time)",
                  output_path=dst, steps=steps)

    acts = [select(ids, a.get("select_all")), "object-to-path", BOOL_OPS[op]] + export_tail(dst)
    good, _o, e = run_actions(src, acts, expect=dst)
    if not good:
        return fail(e, action_chain=";".join(acts))
    return ok(f"{op} applied", output_path=dst, action_chain=";".join(acts))


@tool("path_convert", group="path",
      params="input_path output_path kind object_ids select_all value",
      summary=
        "Convert paths and shapes: object-to-path, stroke-to-path, text-to-path, combine, "
        "break-apart, simplify, flatten, fracture, to-guides, to-marker, to-pattern. Set "
        "with kind.")
def path_convert(a):
    kind = a.get("kind", "object-to-path")
    allowed = {"object-to-path": "object-to-path",
               "stroke-to-path": "object-stroke-to-path",
               "text-to-path": "object-to-path",
               "to-guides": "object-to-guides",
               "to-marker": "object-to-marker",
               "to-pattern": "object-to-pattern",
               "unlink-clones": "object-unlink-clones",
               "combine": "path-combine",
               "break-apart": "path-break-apart",
               "simplify": "path-simplify",
               "flatten": "path-flatten",
               "fracture": "path-fracture"}
    if kind not in allowed:
        return fail(f"unknown kind. Use: {', '.join(allowed)}")
    acts = [select(a.get("object_ids"), a.get("select_all", not a.get("object_ids"))), allowed[kind]] \
        + export_tail(a["output_path"])
    good, _o, e = run_actions(a["input_path"], acts, expect=a["output_path"])
    return ok(f"{kind} applied", output_path=a["output_path"]) if good else fail(e)


@tool("path_geometry", group="path",
      params="input_path output_path kind object_id value widths linejoin rows cols cx cy dx dy new_id keep_source",
      summary=
        "Computed path geometry: offset/inset (Inkscape's one real headless gap), fillet, "
        "chamfer, powerstroke, taper, mirror, radial-repeat. Semantics read from "
        "Inkscape's own source so results match the GUI.")
def path_geometry(a):
    """Geometry Inkscape will not do headlessly - offset/inset, fillet/chamfer,
    variable-width strokes, mirror, radial repeat. Semantics matched to the source."""
    if GEO is None or DOC is None:
        return fail("geometry modules unavailable")
    kind = a.get("kind", "")
    src, dst = a["input_path"], a["output_path"]
    oid = a.get("object_id") or (a.get("object_ids") or [None])[0]
    if not oid:
        return fail("object_id is required")
    info, err = DOC.read_path(src, oid)
    if err:
        return fail(err)

    if kind in ("offset", "outset", "inset"):
        dist = float(a.get("value", 2.0))
        if kind == "inset":
            dist = -abs(dist)
        elif kind == "outset":
            dist = abs(dist)
        d, e = GEO.offset_path(info["d"], dist,
                               linejoin=a.get("linejoin") or info["linejoin"],
                               miterlimit=a.get("miterlimit") or info["miterlimit"],
                               fill_rule=info["fill_rule"],
                               inkscape_semantics=a.get("inkscape_semantics", True))
        note = (f"join={a.get('linejoin') or info['linejoin']} (from the object's own "
                f"stroke-linejoin, as Inkscape does), miter={info['miterlimit']}, "
                f"applied offset = 0.5 x {abs(dist)} per Inkscape's convention")
    elif kind in ("fillet", "chamfer"):
        d, e = GEO.fillet_path(info["d"], float(a.get("value", 8.0)), mode=kind,
                               chamfer_steps=int(a.get("chamfer_steps", 1)))
        note = f"{kind} radius={a.get('value', 8.0)}"
    elif kind in ("powerstroke", "taper"):
        d, e = GEO.variable_stroke(
            info["d"],
            widths=a.get("widths"),
            profile="powerstroke" if kind == "powerstroke" else "taper",
            w_start=float(a.get("w_start", 0.5)),
            w_mid=float(a.get("w_mid", 6.0)),
            w_end=float(a.get("w_end", 0.5)))
        note = f"{kind} -> filled outline"
    elif kind == "mirror":
        d, e = GEO.mirror_path(info["d"], float(a["x1"]), float(a["y1"]),
                               float(a["x2"]), float(a["y2"]),
                               keep_original=a.get("keep_original", True))
        note = "mirror across the given line"
    elif kind == "radial-repeat":
        d, e = GEO.radial_repeat(info["d"], float(a["cx"]), float(a["cy"]),
                                 num_copies=int(a.get("num_copies", 6)),
                                 starting_angle=float(a.get("starting_angle", 0.0)),
                                 rotation_angle=float(a.get("rotation_angle", 60.0)),
                                 copies_to_360=a.get("copies_to_360", True),
                                 keep_original=a.get("keep_original", True))
        note = "copy_rotate defaults: 6 copies, 360/n spacing"
    else:
        return fail("kind must be one of: offset, outset, inset, fillet, chamfer, "
                    "powerstroke, taper, mirror, radial-repeat")

    if e:
        return fail(e)
    r = DOC.replace_path_d(src, dst, oid, d, new_id=a.get("new_id"),
                           keep_original=a.get("keep_source", False),
                           style_override=a.get("style"))
    if not r.get("success"):
        return fail(r.get("error"))
    return ok(f"{kind} applied - {note}", output_path=dst, new_id=r["new_id"],
              d_length=len(d))


@tool("path_effect", group="path",
      params="input_path output_path operation effect object_id params new_id",
      summary=
        "The 8 live path effects with no other headless route: sketch, rough_hatches, "
        "spiro, bspline, dynastroke, lattice, knot, vonkoch. Parameters and defaults "
        "taken from Inkscape's lpe-*.cpp. operation: list | apply.")
def path_effect(a):
    """The 8 artistic LPEs that have no extension twin and cannot run headlessly.
    Parameters and defaults taken from Inkscape's own lpe-*.cpp sources."""
    if ART is None or DOC is None:
        return fail("artistic module unavailable")
    op = a.get("operation", "apply")
    if op == "list":
        return ok(f"{len(ART_EFFECTS)} artistic effects",
                  effects={k: {"about": v[0], "params": v[1]}
                           for k, v in ART_EFFECTS.items()})
    eff = a.get("effect", "")
    if eff not in ART_EFFECTS:
        return fail(f"unknown effect '{eff}'. Use: {', '.join(ART_EFFECTS)}",
                    hint="operation='list' shows every parameter and its Inkscape default")
    oid = a.get("object_id") or (a.get("object_ids") or [None])[0]
    if not oid:
        return fail("object_id is required")
    info, err = DOC.read_path(a["input_path"], oid)
    if err:
        return fail(err)

    params = dict(ART_EFFECTS[eff][1])
    for k, v in (a.get("params") or {}).items():
        if k not in params:
            return fail(f"'{k}' is not a parameter of {eff}",
                        valid_params=sorted(params))
        params[k] = v
    try:
        d, e = getattr(ART, eff)(info["d"], **params)
    except Exception as ex:                                       # noqa: BLE001
        return fail(f"{type(ex).__name__}: {ex}")
    if e and not d:
        return fail(e if isinstance(e, str) else str(e))
    if not d:
        return fail(f"{eff} produced no geometry")

    style = a.get("style")
    if style is None and eff in ("sketch", "spiro", "bspline", "knot", "vonkoch"):
        # these produce open strokes, so a fill would be wrong
        style = "fill:none;stroke:#222;stroke-width:1.4;stroke-linecap:round"
    r = DOC.replace_path_d(a["input_path"], a["output_path"], oid, d,
                           new_id=a.get("new_id"),
                           keep_original=a.get("keep_source", False),
                           style_override=style)
    if not r.get("success"):
        return fail(r.get("error"))
    return ok(f"{eff} applied - {ART_EFFECTS[eff][0]}", output_path=a["output_path"],
              new_id=r["new_id"], d_length=len(d), params_used=params)
