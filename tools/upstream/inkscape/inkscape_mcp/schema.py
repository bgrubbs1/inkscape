"""Per-tool JSON schemas, built from one shared parameter dictionary.

v1 advertised a single union schema on all 23 tools -- every parameter the server
understands, all optional. It kept the tool list small but told a caller nothing about
which parameters a given tool actually reads.

Now each tool declares its own `params` whitelist and gets a schema containing only
those, while the type of each parameter is still defined exactly once, here. Adding a
parameter to a tool means adding its name to that tool's `params`; adding a genuinely
new parameter means one line in PARAMS.
"""

S = {"type": "string"}
N = {"type": "number"}
B = {"type": "boolean"}
O = {"type": "object"}
SL = {"type": "array", "items": {"type": "string"}}
NL = {"type": "array", "items": {"type": "number"}}
AL = {"type": "array"}

#: Every parameter the server understands, with its JSON type and description.
PARAMS = {
    # paths
    "input_path": (S, "Source file to read."),
    "output_path": (S, "File to write. Overwritten if it exists."),
    "output_dir": (S, "Directory to write multiple files into."),
    # selection
    "object_ids": (SL, "SVG element ids to act on. Explicit ids always win over "
                       "select_all."),
    "object_id": (S, "A single SVG element id."),
    "select_all": (B, "Act on every object. Ignored when object_ids is given."),
    # dispatch
    "operation": (S, "Which operation to run. See the tool summary for valid values."),
    "kind": (S, "Which variant to run. See the tool summary for valid values."),
    "area": (S, "Which sub-area of the document to work on."),
    # generic
    "name": (S, "Name of the attribute, property, filter, effect or extension."),
    "value": (S, "Value to set."),
    "query": (S, "Search string."),
    "limit": (N, "Maximum number of results."),
    "params": (O, "Extra parameters, passed through to the underlying effect."),
    "timeout": (N, "Seconds before the Inkscape call is abandoned."),
    "new_id": (S, "id to give the object this tool creates."),
    "label": (S, "Human-readable label."),
    "index": (N, "Zero-based index."),
    # geometry
    "x": (N, "X coordinate."), "y": (N, "Y coordinate."),
    "dx": (N, "X offset."), "dy": (N, "Y offset."),
    "cx": (N, "Centre X."), "cy": (N, "Centre Y."),
    "x1": (N, "Start X."), "y1": (N, "Start Y."),
    "x2": (N, "End X."), "y2": (N, "End Y."),
    "width": (N, "Width."), "height": (N, "Height."),
    "rows": (N, "Number of rows."), "cols": (N, "Number of columns."),
    "margin": (N, "Extra space added around the result."),
    "ratio": (N, "Position along a segment, 0..1."),
    "widths": (NL, "Per-node stroke widths."),
    "linejoin": (S, "miter | round | bevel."),
    "units": (S, "px | pt | pc | mm | cm | in."),
    # style
    "style": (S, "A CSS style string."),
    "colors": (AL, "List of colours."),
    "stops": (AL, "Gradient stops."),
    "apply_to": (S, "fill or stroke."),
    "opacity": (N, "Opacity, 0..1."),
    "visible": (B, "Whether the layer is visible."),
    "locked": (B, "Whether the layer is locked."),
    "position": (N, "Position in the stacking order."),
    "layer_id": (S, "Layer id to act on."),
    "tweaks": (O, "Per-primitive overrides for a preset filter."),
    "effect": (S, "Which live path effect to apply."),
    "target": (S, "Target object or path."),
    "keep_source": (B, "Keep the original object as well as the result."),
    # export
    "dpi": (N, "Export resolution in dots per inch."),
    "dpis": (NL, "Several DPI values, for a multi-resolution export."),
    "format": (S, "Output format: png, svg, pdf, ps, eps."),
    "background": (S, "Background colour for the export."),
    "background_opacity": (N, "Background opacity, 0..1."),
    "text_to_path": (B, "Outline text on export, so fonts are not required."),
    "plain_svg": (B, "Strip Inkscape-specific markup on SVG export."),
    "png_compression": (N, "PNG compression level, 0..9."),
    "ps_level": (N, "PostScript level."),
    "pdf_version": (S, "PDF version string."),
    "id": (S, "Export only the object with this id."),
    "id_only": (B, "Export only the selected id, hiding everything else."),
    "area_drawing": (B, "Export the drawing bounds rather than the page."),
    "area_page": (B, "Export the page bounds."),
    "ignore_filters": (B, "Skip SVG filters when exporting."),
    "force_full": (B, "Do the full operation even when a shortcut exists."),
    # raw actions
    "actions": (S, "A raw Inkscape action chain, semicolon separated."),
    "scope": (S, "app (headless) or win (GUI only)."),
    "ignore_scope": (B, "Run even when the action is known to be window-scoped."),
    # optimise
    "precision": (N, "Decimal places to round coordinates to."),
    "strip_metadata": (B, "Remove inkscape:, sodipodi: and RDF markup."),
    "prune_defs": (B, "Remove unreferenced entries from <defs>."),
    "drop_empty_groups": (B, "Remove containers that paint nothing."),
    "strip_default_style": (B, "Drop style properties that restate the SVG default."),
    "strip_unused_ids": (B, "Drop ids nothing references. Off by default: ids may be "
                            "referenced from outside the file."),
    "keep_ids": (SL, "Ids that must never be pruned."),
    "minify": (B, "Collapse whitespace and drop comments."),
    # validate
    "max_file_size_mb": (N, "Fail above this file size."),
    "max_dimension": (N, "Fail above this width or height in px."),
    "min_painted_shapes": (N, "Fail below this many painted shapes."),
    "pattern": (S, "Filename glob when auditing a directory."),
    # analyse
    "max_depth": (N, "How deep to walk the structure tree."),
    "require_inkscape": (B, "Fail the self-test when no Inkscape binary is "
                            "found, instead of skipping those checks."),
    # animate
    "preset": (S, "Named animation preset."),
    "attribute": (S, "SVG attribute to animate."),
    "values": (S, "Semicolon-separated keyframe values."),
    "from": (S, "Start value."),
    "to": (S, "End value."),
    "dur": (N, "Duration in seconds."),
    "repeat": (N, "Repeat count. 0 means indefinite."),
    "begin": (S, "When the animation starts."),
    "freeze": (B, "Hold the final value instead of resetting."),
    "easing": (S, "Easing curve name."),
    "transform_type": (S, "translate | scale | rotate | skewX | skewY."),
    "path_id": (S, "id of a <path> in the document to use as a motion path."),
    "path_d": (S, "Inline path data to use as a motion path."),
    "rotate_along_path": (B, "Turn the object to follow the motion path."),
    "css_class": (S, "Class name for the injected CSS animation."),
    "keyframes": (S, "CSS @keyframes body."),
}


def build(param_names):
    """A JSON schema object for one tool's parameter whitelist."""
    props = {}
    for p in param_names:
        entry = PARAMS.get(p)
        if entry is None:
            # An unknown name is a typo in a @tool declaration; expose it as a
            # permissive property rather than dropping it silently.
            props[p] = {"type": "string"}
            continue
        jtype, desc = entry
        props[p] = dict(jtype, description=desc)
    return {"type": "object", "properties": props}


def unknown_params():
    """Parameter names used by tools that are missing from PARAMS. For the self-test."""
    from .toolkit import REGISTRY
    missing = {}
    for t in REGISTRY.values():
        bad = [p for p in t.params if p not in PARAMS]
        if bad:
            missing[t.name] = bad
    return missing
