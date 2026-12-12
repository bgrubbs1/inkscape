# Verified Inkscape findings

Every entry was confirmed by **running it against the binary and inspecting the output
file**, not read from documentation, not inferred from the source.

**Test environment:** Inkscape 1.4.2 (f4327f4, 2025-05-13) · Windows 11 · Python 3.14.2

The unifying problem: **Inkscape exits `0` when an action does not exist.** It prints
`could not find action for: X` on stderr and carries on. Any wrapper that trusts the
exit code reports a successful operation that never happened. That single behaviour is
why this project checks output files instead of return codes.

---

## 1. `file-vacuum-defs` and `file-cleanup` do not exist

**Severity: high, the other Inkscape MCP server calls both.**

```bash
$ inkscape t.svg --actions="file-vacuum-defs;file-cleanup;export-filename:o.svg;export-do"
InkscapeApplication::parse_actions: could not find action for: file-vacuum-defs
InkscapeApplication::parse_actions: could not find action for: file-cleanup
$ echo $?
0
```

Neither name appears in the 348-action registry or in `--action-list`. The reference
implementation's `_optimize_svg()` and `_scour_svg()` are built on these two names, so
both report success and change nothing.

**What we do:** optimisation happens in Python, see finding 2 for why there is no
action-based alternative.

---

## 2. `vacuum-defs` exists, and is a silent no-op headlessly

**Severity: high, this is the "correct" name, and it still does nothing.**

Fixture: an SVG containing `<linearGradient id="unusedGrad">` that nothing references.

| Action chain | `unusedGrad` removed? |
|---|---|
| `vacuum-defs` | no |
| `select-all:all;vacuum-defs` | no |
| `vacuum-defs;vacuum-defs` | no |
| `vacuum-defs;export-plain-svg:true` | no |

No error, no warning, exit `0`, output byte-identical to the baseline export.

The registry lists `vacuum-defs` with `scope: "group"`. The GUI equivalent that *does*
work, `document-cleanup`, is `scope: "win"`, it needs a running Inkscape window and is
unreachable from `--actions`.

**What we do:** `engines/optimize.py` prunes unreferenced defs itself, tracing `url(#id)`,
`href="#id"` and style references iteratively until the graph settles (removing a
gradient can orphan the gradient it inherited from).

---

## 3. `fit-canvas-to-drawing` is in the registry but not in the binary

**Severity: medium, a registry entry that lies.**

```bash
$ inkscape p.svg --actions="fit-canvas-to-drawing;export-filename:o.svg;export-do"
InkscapeApplication::parse_actions: could not find action for: fit-canvas-to-drawing

$ inkscape --action-list | grep fit-canvas
fit-canvas-to-selection:  Fit the page to the current selection
```

`inkscape_actions.json` lists it as `scope: "app"`, sourced from
`actions-edit-document.cpp`. The shipped 1.4.2 binary does not expose it at all.

**This is the general lesson:** the registry is extracted from the **source tree**. Your
installed binary is a different thing. The registry is an index for discovery, never a
guarantee.

**What we do:** `actions.explain_unknown()` distinguishes four cases and names the
working alternative from the `DEAD_ENTRIES` table. An action that
is in the registry but rejected at runtime gets told so explicitly, rather than the
previous message, which suggested the name it had just rejected:

> `'fit-canvas-to-drawing' is not a known action. Did you mean: fit-canvas-to-drawing?`

---

## 4. `page-fit-to-selection` is the action that actually fits to drawing

**Severity: n/a, this is the fix for finding 3.**

Its own help text: *"Fit the page to the current selection **or the drawing if there is
no selection**."* With nothing selected it is exactly fit-to-drawing.

Fixture, one cubic Bézier whose curve bulges past its control points:

```xml
<path d="M 50,50 C 90,10 150,90 190,50 L 190,120 Z"/>
```

| Method | Result height | Correct? |
|---|---|---|
| `page-fit-to-selection` | **81.547005** | yes, true curve bounds |
| `select-all:all;fit-canvas-to-selection` | **81.547005** | yes |
| attribute arithmetic | 70 | **no**, control-point box, crops the bulge |

This is why `engines/canvas.py` prefers Inkscape and only falls back to attribute maths when no
binary is available, and when it does fall back, it **names the elements it could not
measure** rather than silently returning a box that crops the drawing.

---

## 5. Attribute-only paint detection fails on every Inkscape file

**Severity: high, false failures on the exact files the tool targets.**

The reference implementation decides whether a shape is painted with:

```python
if el.get("fill") not in (None, "none") or el.get("stroke") not in (None, "none"):
```

Inkscape writes paint into `style="fill:#3366cc;stroke:#000"`, not into `fill=` /
`stroke=` attributes. Measured on a two-shape Inkscape-authored fixture:

| Detector | Painted shapes counted | Verdict |
|---|---|---|
| attribute-only | **0** | "No drawable shapes with stroke or fill detected" |
| style-aware (this repo) | **2** | passes |

**What we do:** `engines/validate.py` resolves paint the way a renderer does: own `style`, then
own presentation attribute, then inherited from ancestors. It honours SVG's initial
`fill: black`, so a shape with no fill declared at all still counts as painted.

---

## 6. `--batch-process` silently discards `--export-filename`

**Severity: high.** Found while repairing the upstream `inkscape-mcp` clone.

With `--batch-process` present, Inkscape exits `0` and writes **nothing**. The identical
command without it exports correctly. The trade-off is a brief GUI flash instead of a
silent, falsely-successful failure, worth it.

---

## 7. `--no-remote-resources` is not a valid option

**Severity: medium.** Not recognised on 1.4.2; confirmed absent from `--help-all`.
Every export carrying it failed with `Unknown option --no-remote-resources`.

---

## 8. `text-convert-to-glyphs` crashes Inkscape

**Severity: high, process death, not an error return.**

On a document containing a single `<text>` element, Inkscape prints
`Emergency save activated!` and exits.

**What we do:** `actions.py` carries a `CRASHERS` table and refuses the call with a
pointer to `path_convert kind="object-to-path"`, which outlines text correctly on the
same file.

---

## 9. `export-plain-svg` strips only some editor state

Measured on the fixture from finding 2: `sodipodi` references drop from 5 to 2, file
size from 1673 to 1204 bytes. Useful, but it is **not** a cleanup, `unusedGrad`
survives, and so do the remaining namespace declarations.

**What we do:** `svg_optimize strip_metadata=true` removes the `inkscape:`, `sodipodi:`,
RDF and Dublin Core elements and attributes properly.

---

## 10. Booleans need `object-to-path`, and only take two objects

Inherited from v1 and still true. `path-union` and friends silently no-op on `<rect>` /
`<circle>`, they operate on paths. And Inkscape's boolean ops combine exactly two
objects at a time.

**What we do:** `path_boolean` inserts `object-to-path` automatically and chains pairwise
for more than two objects.

---

## How to add to this file

1. Build the smallest fixture that shows the behaviour.
2. Run the chain against the real binary.
3. **Inspect the output file**, never the exit code.
4. Record the command, the observed output, and the working alternative.
5. Encode the workaround in the module, with the evidence in its docstring.
