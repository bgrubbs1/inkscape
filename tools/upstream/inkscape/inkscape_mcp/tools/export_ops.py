"""Getting pixels and files out: single export, batch export, visual preview.

Every export verifies the output file afterwards. Inkscape exits 0 having written
nothing often enough that trusting the return code is how wrappers end up reporting
successful exports of empty files.
"""

import base64
import os
import re
import tempfile

from ._base import (engine, export_tail, fail, ok, requires, run_actions, select,
                    tool)

DOCX = engine("document")



@tool("export_file", group="export",
      params="input_path output_path dpi width height margin area background background_opacity id id_only text_to_path plain_svg ignore_filters area_drawing area_page png_compression ps_level pdf_version",
      summary=
        "Export to PNG, SVG, PDF, PS or EPS with full control: dpi, size, margin, area, "
        "background, text-to-path, compression. Verifies the output exists and is "
        "non-empty, because Inkscape exits 0 on an empty export.")
def export_file(a):
    """Full export control - dpi, size, margin, area, background, text-to-path."""
    out = a["output_path"]
    pre = []
    for key, act in (("dpi", "export-dpi"), ("width", "export-width"),
                     ("height", "export-height"), ("margin", "export-margin"),
                     ("area", "export-area"), ("background", "export-background"),
                     ("background_opacity", "export-background-opacity"),
                     ("id", "export-id"), ("png_compression", "export-png-compression"),
                     ("ps_level", "export-ps-level"), ("pdf_version", "export-pdf-version")):
        if a.get(key) is not None:
            pre.append(f"{act}:{a[key]}")
    for key, act in (("text_to_path", "export-text-to-path"),
                     ("area_drawing", "export-area-drawing"),
                     ("area_page", "export-area-page"),
                     ("id_only", "export-id-only"),
                     ("ignore_filters", "export-ignore-filters")):
        if a.get(key) is not None:
            pre.append(f"{act}:{'true' if a[key] else 'false'}")
    acts = pre + export_tail(out, plain_svg=a.get("plain_svg", True))
    good, _o, e = run_actions(a["input_path"], acts, timeout=300, expect=out)
    if not good:
        return fail(e, action_chain=";".join(acts))
    size = os.path.getsize(out) if os.path.exists(out) else 0
    if size == 0:
        return fail(f"export produced a 0-byte file at {out}", action_chain=";".join(acts))
    return ok(f"exported {out} ({size} bytes)", output_path=out, bytes=size,
              action_chain=";".join(acts))


@tool("export_batch", group="export",
      params="input_path output_dir operation format dpi dpis",
      summary=
        "Batch export. operation='layers-to-files' writes every Inkscape layer to its own "
        "file; operation='multi-dpi' writes one document at several DPIs. Reports "
        "per-item success so one bad layer does not hide the rest.")
def export_batch(a):
    """Batch export: every layer to its own file, or one file at several DPIs."""
    op = a.get("operation", "layers-to-files")
    src = a["input_path"]
    out_dir = a.get("output_dir") or os.path.dirname(os.path.abspath(src))
    os.makedirs(out_dir, exist_ok=True)
    stem = os.path.splitext(os.path.basename(src))[0]
    fmt = (a.get("format") or "png").lower().lstrip(".")

    if op == "multi-dpi":
        dpis = a.get("dpis") or [96, 192, 384]
        made, errors = [], []
        for d in dpis:
            out = os.path.join(out_dir, f"{stem}@{int(d)}dpi.{fmt}")
            acts = [f"export-dpi:{int(d)}", f"export-type:{fmt}"] + \
                   export_tail(out, plain_svg=False)
            good, _o, e = run_actions(src, acts, timeout=300, expect=out)
            if good:
                made.append({"dpi": int(d), "path": out,
                             "bytes": os.path.getsize(out)})
            else:
                errors.append({"dpi": int(d), "error": e})
        if not made:
            return fail("every DPI export failed", errors=errors)
        return ok(f"exported {len(made)} of {len(dpis)} DPI variants",
                  files=made, errors=errors or None, output_dir=out_dir)

    if op == "layers-to-files":
        if DOCX is None:
            return fail("document module unavailable")
        listing = DOCX.layers(src, None, operation="list")
        layers = listing.get("layers") or []
        if not layers:
            return fail("no Inkscape layers found. Layers are "
                        "<g inkscape:groupmode='layer'>; this document has none. "
                        "Use document_edit area='layers' operation='list' to confirm.")
        made, errors = [], []
        for lay in layers:
            lid = lay.get("id")
            if not lid:
                continue
            label = (lay.get("label") or lid)
            safe = re.sub(r"[^\w.-]+", "_", label).strip("_") or lid
            out = os.path.join(out_dir, f"{stem}_{safe}.{fmt}")
            acts = [f"export-id:{lid}", "export-id-only:true",
                    f"export-type:{fmt}"]
            if a.get("dpi"):
                acts.insert(0, f"export-dpi:{int(a['dpi'])}")
            acts += export_tail(out, plain_svg=(fmt == "svg"))
            good, _o, e = run_actions(src, acts, timeout=300, expect=out)
            if good:
                made.append({"layer": label, "id": lid, "path": out,
                             "bytes": os.path.getsize(out)})
            else:
                errors.append({"layer": label, "id": lid, "error": e})
        if not made:
            return fail("no layer exported successfully", errors=errors)
        return ok(f"exported {len(made)} of {len(layers)} layers to {fmt}",
                  files=made, errors=errors or None, output_dir=out_dir)

    return fail("operation must be 'layers-to-files' or 'multi-dpi'")


@tool("export_preview", group="export",
      params="input_path output_path dpi",
      summary=
        "Render to PNG and RETURN THE IMAGE, so the calling model sees its own work. A "
        "chain that 'succeeds' and produces a blank canvas is obvious in a picture and "
        "invisible in a JSON payload.")
def export_preview(a):
    """Render to PNG and RETURN THE IMAGE so the agent can see its own work."""
    src = a["input_path"]
    dpi = a.get("dpi", 96)
    out = a.get("output_path") or os.path.join(tempfile.gettempdir(), "inkscape_mcp_server_render.png")
    acts = [f"export-dpi:{dpi}", "export-type:png"] + export_tail(out, plain_svg=False)
    good, _o, e = run_actions(src, acts, timeout=300, expect=out)
    if not good or not os.path.exists(out):
        return fail(e or "render produced no file")
    raw = open(out, "rb").read()
    if len(raw) > 4_000_000 and not a.get("force_full"):
        return ok(f"rendered {out} ({len(raw)} bytes) - too large to inline, "
                  f"lower the dpi or pass force_full", output_path=out, bytes=len(raw))
    return {"success": True, "message": f"rendered at {dpi} dpi", "output_path": out,
            "bytes": len(raw),
            "_image": {"data": base64.b64encode(raw).decode(), "mimeType": "image/png"}}
