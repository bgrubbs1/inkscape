"""Whole-document SVG operations: optimise, validate, analyse, animate.

All four are pure Python. Optimisation is Python because Inkscape's vacuum-defs is a
verified silent no-op headlessly; the other three have no Inkscape equivalent at all.
See docs/inkscape-findings.md.
"""

from ._base import engine, fail, ok, requires, tool

OPT = engine("optimize")
VAL = engine("validate")
ANIM = engine("animate")
ANA = engine("analyze")



@tool("svg_optimize", group="svg",
      params="input_path output_path precision strip_metadata prune_defs drop_empty_groups strip_default_style strip_unused_ids keep_ids minify",
      summary=
        "REAL SVG optimisation: prune unreferenced defs, strip inkscape:/sodipodi:/RDF "
        "cruft, drop empty groups, round coordinates, remove default style properties, "
        "minify. Done in Python because Inkscape's own vacuum-defs is a VERIFIED silent "
        "no-op headlessly and document-cleanup is window-scoped. Reports bytes saved.")
def svg_optimize(a):
    """Real SVG optimization. Inkscape's vacuum-defs is a verified headless no-op."""
    if OPT is None:
        return fail("optimize module unavailable")
    return OPT.optimize(
        a["input_path"], a["output_path"],
        precision=a.get("precision", 3),
        strip_metadata=a.get("strip_metadata", True),
        prune_defs=a.get("prune_defs", True),
        drop_empty_groups=a.get("drop_empty_groups", True),
        strip_default_style=a.get("strip_default_style", True),
        strip_unused_ids=a.get("strip_unused_ids", False),
        keep_ids=a.get("keep_ids"),
        minify=a.get("minify", True))


@tool("svg_validate", group="svg",
      params="input_path operation max_file_size_mb max_dimension min_painted_shapes pattern",
      summary=
        "SVG quality assurance. operation: validate | viewbox | stroke_fill | size_limits "
        "| audit_web | audit_pack (a whole directory). Paint detection reads style= AND "
        "presentation attributes AND inherited paint, so Inkscape-authored files are not "
        "falsely reported as empty.")
def svg_validate(a):
    """SVG QA. Style-aware paint detection, unlike attribute-only checkers."""
    if VAL is None:
        return fail("validate module unavailable")
    return VAL.validate(
        a["input_path"], operation=a.get("operation", "validate"),
        max_file_size_mb=a.get("max_file_size_mb", 10.0),
        max_dimension=a.get("max_dimension", 16384.0),
        min_painted_shapes=a.get("min_painted_shapes", 0),
        pattern=a.get("pattern", "*.svg"))


@tool("svg_analyze", group="svg",
      params="input_path operation max_depth",
      summary=
        "Document analysis. operation: statistics | structure | dimensions | quality | "
        "full. The quality score runs 11 weighted checks and explains every deduction "
        "with the tool call that fixes it.")
def svg_analyze(a):
    """Statistics, structure, dimensions and a weighted quality score."""
    if ANA is None:
        return fail("analyze module unavailable")
    return ANA.analyze(a["input_path"], operation=a.get("operation", "full"),
                       max_depth=int(a.get("max_depth", 6)))


@tool("svg_animate", group="svg",
      params="input_path output_path operation object_ids preset attribute values from to dur repeat begin freeze easing transform_type cx cy path_id path_d rotate_along_path css_class keyframes",
      summary=
        "SMIL and CSS animation applied to objects ALREADY IN THE DOCUMENT, by id. "
        "operation: list_presets | apply_preset | animate | transform | motion | color | "
        "css. 12 presets, 7 easing curves, motion along any path in the document. "
        "Inkscape has no animation action of any kind.")
def svg_animate(a):
    """SMIL and CSS animation applied to objects already in the document."""
    if ANIM is None:
        return fail("animate module unavailable")
    return ANIM.animate(
        a.get("input_path"), a.get("output_path"),
        operation=a.get("operation", "list_presets"),
        object_ids=a.get("object_ids"), preset=a.get("preset"),
        attribute=a.get("attribute") or a.get("name"),
        values=a.get("values"), from_=a.get("from"), to=a.get("to"),
        dur=a.get("dur", 2.0), repeat=a.get("repeat", 0),
        begin=a.get("begin"), freeze=a.get("freeze", False),
        easing=a.get("easing", "ease-in-out"),
        transform_type=a.get("transform_type", "rotate"),
        cx=a.get("cx"), cy=a.get("cy"),
        path_id=a.get("path_id"), path_d=a.get("path_d"),
        rotate_along_path=a.get("rotate_along_path", True),
        css_class=a.get("css_class"), keyframes=a.get("keyframes"))
