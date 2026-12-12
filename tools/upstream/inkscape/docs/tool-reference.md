# Tool reference

23 tools, named `<group>_<action>`. The group prefix mirrors the module layout, so
`path_boolean` lives in `inkscape_mcp/tools/path_ops.py`.

| Group | Tools |
|---|---|
| `path` | `path_boolean` `path_convert` `path_geometry` `path_effect` |
| `object` | `object_transform` `object_style` `object_arrange` `object_clone` `object_filter` `object_compose` `object_query` |
| `document` | `document_edit` |
| `svg` | `svg_optimize` `svg_validate` `svg_analyze` `svg_animate` |
| `export` | `export_file` `export_batch` `export_preview` |
| `action` | `action_run` `action_find` |
| `extension` | `extension_run` |
| `server` | `server_info` |

Most tools take `input_path`, and `output_path` when they write. Some do not:
`server_info` takes only `operation`, `action_find` searches the registry, and the
`list` operations of `path_effect`, `object_filter`, `extension_run` and `svg_animate`
need no file at all. Each tool advertises only the parameters it reads, so `tools/list`
shows a real signature rather than a union of everything.

Legend: **A** = Inkscape actions · **E** = Inkscape extensions · **P** = pure Python

---

## Geometry and shape

### `path_boolean`. A
Boolean ops with the correct `path-*` names, automatic `object-to-path`, and pairwise
chaining for more than two objects.

| Param | Notes |
|---|---|
| `operation` | `union` `difference` `intersection` `exclusion` `division` `cut` |
| `object_ids` | at least two, or set `select_all` |
| `select_all` | boolean |

> `path-union` silently no-ops on `<rect>`/`<circle>`, and Inkscape combines only two
> objects at a time. Both are handled for you.

### `path_convert`. A
`object-to-path`, `stroke-to-path`, `text-to-path`, `combine`, `break-apart`, `simplify`,
`flatten`, `fracture`, `to-guides`, `to-marker`, `to-pattern`. Set with `kind`.

### `object_transform`. A
`translate` `scale` `rotate` `grow` `flip`. Real geometry, headless.
Params: `kind`, `value`, `object_ids`, `select_all`.

### `path_geometry`. P
Offset/inset (Inkscape's one real gap), `fillet`, `chamfer`, `powerstroke`, `taper`,
`mirror`, `radial-repeat`. Semantics read from Inkscape's own source.
Params: `kind`, `object_id`, `value`, `widths`, `linejoin`, `rows`, `cols`, `cx`, `cy`.

### `object_arrange`. A
`align`, `distribute`, `remove-overlaps`, `rearrange` (raise/lower). Params: `kind`, `value`.

---

## Appearance

### `object_style`. A
Set **any** XML attribute or CSS property on a selection.
Params: `kind` (`property` | `attribute`), `name`, `value`, `object_ids`, `select_all`.

### `object_filter`. P + A
Inkscape's **212 preset filters**, the whole Filters menu: bevels, metal, jelly, glass,
textures, shadows, glows, distortion.
Params: `operation` (`list` | `menus` | `apply`), `name`, `object_ids`, `tweaks`.

### `path_effect`. P
The 8 live path effects with no other headless route: `sketch`, `rough_hatches`, `spiro`,
`bspline`, `dynastroke`, `lattice`, `knot`, `vonkoch`. Defaults taken from Inkscape's
`lpe-*.cpp`.
Params: `operation` (`list` | `apply`), `effect`, `object_id`, `params`.

### `object_clone`. P
Tiled clones as real `<use>` links, and duplicate. Neither exists as an Inkscape action.
Params: `operation`, `object_id`, `rows`, `cols`, `dx`, `dy`, `scale_step`,
`rotate_step`, `opacity_step`, `use_clones`.

### `object_compose`. A + P
Text on path, flow text into a shape, clones, clip/mask (incl. Power Clip),
group/ungroup, trace bitmap, fill-between-paths.

---

## Document

### `document_edit`. P (+ A for canvas)
`area` selects the sub-tool.

| `area` | Operations |
|---|---|
| `layers` | `list` `get` `create` `rename` `delete` `show` `hide` `lock` `unlock` `reorder` `move-objects` |
| `gradient` | linear, radial, **mesh**, `stops`, `colors`, `rows`, `cols`, `apply_to` |
| `pages` | `list` `add` `delete` (Inkscape 1.2+ multipage) |
| `nodes` | `list` `move` `insert` `delete`, node-level path editing |
| `fonts` | enumerate installed fonts, `query`, `limit` |
| `canvas` | `info` `fit-to-drawing` `resize` `set-viewbox` `set-units` |

`canvas fit-to-drawing` uses Inkscape's `page-fit-to-selection` for exact path bounds,
and falls back to attribute maths only without a binary, naming the elements it could
not measure. See [inkscape-findings.md](inkscape-findings.md) §3–4.

Units: `px` `pt` `pc` `mm` `cm` `in`.

---

## Output

### `export_file`. A
Full export control: `dpi`, `width`, `height`, `margin`, `area`, `background`,
`background_opacity`, `id`, `id_only`, `text_to_path`, `ignore_filters`,
`png_compression`, `ps_level`, `pdf_version`, `plain_svg`.

Verifies the output exists **and is non-zero**, because Inkscape exits `0` on an empty
export.

### `export_preview`. A
Render to PNG and **return the image** so the calling model sees its own work.
Params: `input_path`, `dpi`, `output_path` (optional).

### `export_batch`. A *(v2)*

| `operation` | Does |
|---|---|
| `layers-to-files` | every Inkscape layer to its own file |
| `multi-dpi` | one document at several DPIs |

Params: `output_dir`, `format` (default `png`), `dpi`, `dpis` (default `[96,192,384]`).
Reports per-item success **and** failure, so one bad layer does not hide the rest.

---

## Analysis and QA

### `object_query`. A
Real bounding boxes for every object via `--query-all`.

### `svg_analyze`. P *(v2)*

| `operation` | Returns |
|---|---|
| `statistics` | sizes, counts, path nodes, tag histogram |
| `structure` | nesting tree (`max_depth`, default 6) |
| `dimensions` | width/height/viewBox/aspect ratio |
| `quality` | score /100, grade A–F, weighted issues |
| `full` | all of the above |

The quality score runs **11 weighted checks** and explains every deduction with the tool
call that fixes it. Unused-defs detection shares its reference collector with
`svg_optimize`, so the report and the fix always agree.

### `svg_validate`. P *(v2)*

| `operation` | Checks |
|---|---|
| `validate` | viewBox + paint + size |
| `viewbox` | presence and numeric sanity |
| `stroke_fill` | at least one painted shape (`min_painted_shapes`) |
| `size_limits` | `max_file_size_mb` (10), `max_dimension` (16384) |
| `audit_web` | web bundle: scalability + paint + size |
| `audit_pack` | **whole directory** (`pattern`, default `*.svg`), also flags inconsistent viewBox across a pack |

Paint detection reads `style=`, presentation attributes, **and** inherited paint. See
[inkscape-findings.md](inkscape-findings.md) §5.

### `server_info`. P *(v2)*

| `operation` | Returns |
|---|---|
| `status` / `version` / `config` | versions, binary path, module load state, tool count |
| `diagnostics` | actionable problem list |
| `selftest` | round-trips a real document through Inkscape **and** the Python path |
| `help` | all tools with descriptions |

**Run `selftest` first when anything behaves oddly.**

---

## Optimisation

### `svg_optimize`. P *(v2)*

Prune unreferenced defs · strip `inkscape:`/`sodipodi:`/RDF · drop empty groups · round
coordinates · remove default style props · minify. Reports bytes before and after.

| Param | Default | Notes |
|---|---|---|
| `precision` | `3` | decimals; hex colours and `url(#id)` are masked from rounding |
| `strip_metadata` | `true` | editor namespaces and RDF |
| `prune_defs` | `true` | iterative, pruning can orphan further defs |
| `drop_empty_groups` | `true` | keeps any group carrying clip/mask/filter |
| `strip_default_style` | `true` | properties restating the SVG default |
| `strip_unused_ids` | `false` | off by default: ids may be referenced externally |
| `keep_ids` | — | never prune these |
| `minify` | `true` | collapse whitespace, drop comments |

> Done in Python because `vacuum-defs` is a **verified silent no-op** headlessly and
> `document-cleanup` is window-scoped. See [inkscape-findings.md](inkscape-findings.md) §1–2.

---

## Animation

### `svg_animate`. P *(v2)*

Animates objects **already in the document**, by id.

| `operation` | Does |
|---|---|
| `list_presets` | 12 presets, 7 easing curves (no file needed) |
| `apply_preset` | attach a named preset to `object_ids` |
| `animate` | any attribute, `attribute`, `values` or `from`/`to` |
| `transform` | `translate` `scale` `rotate` `skewX` `skewY` |
| `motion` | along `path_id` in the document, or inline `path_d` |
| `color` | fill/stroke, **lifts a conflicting `style=` fill** that would override it |
| `css` | injects `@keyframes` into `<defs>` and applies `css_class` |

Presets: `pulse` `spin` `fade-in` `fade-out` `blink` `bounce` `shake` `float` `pop-in`
`swing` `flash` `wipe`.
Easing: `linear` `ease` `ease-in` `ease-out` `ease-in-out` `bounce` `smooth`.
Timing: `dur` (2.0), `repeat` (`0` = indefinite), `begin`, `freeze`.

Rotation origin defaults to the object's own centre, derived from its attributes.

---

## Escape hatches

### `extension_run`. E
Run any of the **157 bundled Inkscape extensions** headlessly. Pattern along Path,
Envelope, Perspective, Jitter Nodes, gears, QR codes, isometric grids, Hershey text.
Params: `operation` (`list` | `describe` | `run`), `name`, `params`.

> Calling these as Inkscape *actions* silently does nothing. This runs the `.inx` scripts
> properly.

### `action_run`. A
Run any action chain at all. Checks scope first and tells you when an action is
window-only or a dead registry entry.
Params: `actions`, `ignore_scope`.

### `action_find`. P
Search the 348-action registry: name, scope (`app` = headless, `win` = GUI-only), source
file, parameter type. Params: `query`, `scope`, `limit`.
