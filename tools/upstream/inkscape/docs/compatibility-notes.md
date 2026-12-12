# Notes on a related project

These notes record what was learned from reading another Inkscape MCP implementation
while designing this one. They exist because several of its action names turned out
not to work on Inkscape 1.4.2, and understanding why shaped the verification approach
used here.

**Scope and date.** Read on 2026-08-27 against Inkscape 1.4.2 (f4327f4) on Windows 11.
The project is FastMCP-based, roughly 50 modules. No commit was pinned at the time of
reading, so treat the observations below as applying to that date only. If the project
has since changed, these notes are out of date and corrections are welcome.

This is not a claim that one project is better. The two have different goals, and the
section below on what it does better is the more useful half for anyone choosing.

## At a glance

| | inkscape-mcp | inkscape-mcp-server |
|---|---|---|
| Live MCP tools | 11 | 23 |
| Dependencies | FastMCP, pydantic, scour, uv | none, standard library only |
| Install | `uv sync` (~500 KB lockfile) | copy the folder, `python server.py` |
| Bundled extensions reachable | 4 (its own `.inx`) | 157 (all of Inkscape's) |
| Preset filters | 0 | 212 |
| Live path effects | generic `apply_lpe` | 8, defaults from `lpe-*.cpp` |
| Action-scope awareness | none | 348 actions, app/win/group |
| Returns rendered image to the model | no | yes |
| Verifies output file after export | no | yes: existence, size, mtime |

## What that project does that this one does not

- **Persistent shell mode.** `shell_wrapper.py` keeps one Inkscape process alive across
  calls. This repo spawns per call. It is a throughput difference, not a capability one,
  and it is the next thing planned here.
- **Game-asset pipelines.** `sim_art` (icon sheets, GIMP texture push, Resonite UI
  staging, an AI refine loop) and heraldry generation are domain features we have not
  ported and do not currently plan to.
- **A file tool.** `load`/`save`/`list_formats` as first-class operations; here every
  tool is input-path → output-path.
- **LLM discovery** (`list_local_models`), arguably out of scope for an Inkscape server.

## Differences that shaped this design

### Action names that did not resolve

Each was run against Inkscape 1.4.2 on the date above.

| Claim | Reality |
|---|---|
| `optimize_svg` | calls `file-vacuum-defs` and `file-cleanup`; neither resolved on 1.4.2 |
| `scour_svg` | the same two names |
| `check_stroke_fill` | reads the `fill` and `stroke` attributes only, so a file where Inkscape wrote paint into `style` reports no painted shapes |

Because Inkscape exits `0` on unknown actions, a caller that reads the exit code sees
success. That behaviour is the reason this project checks output files instead.
Reproductions are in [inkscape-findings.md](inkscape-findings.md) §1, §2 and §5.

### Capabilities not present there

- **157 bundled extensions**, headlessly (it reaches 4, its own).
- **212 preset filters**, the entire Filters menu.
- **Scope awareness.** 130 of 348 actions are window-scoped and can never work headlessly.
  This server knows which, and says so instead of failing silently.
- **`object_style`**, set any XML attribute or CSS property on a selection.
- **Tiled clones** as real `<use>` links.
- **Offset/inset**, fillet/chamfer, powerstroke, taper, radial repeat.
- **Mesh gradients**, multipage, node-level path editing.
- **Self-test** that round-trips a real document through both execution paths.

### Same feature, different approach

| Feature | inkscape-mcp | here |
|---|---|---|
| Optimisation | two non-existent actions | real Python optimiser, reports bytes saved |
| Validation | attribute-only paint check | style + presentation + inherited paint |
| Animation | **generates a new SVG** with a hardcoded circle | animates **your** objects by id |
| Quality score | 2 checks, `score = 10 - len(issues)` | 11 weighted checks, each with its fix |
| Booleans | direct action call | auto `object-to-path`, pairwise chaining |
| Export | trusts exit code | verifies existence, size, and mtime |
| Errors | generic message | names the cause and the fixing tool call |

On animation: its presets build a new document containing a fixed circle or rectangle,
so an existing document cannot be animated. This project animates objects in a supplied
file by id.

## Summary

The two projects have different shapes. That one is broader in product surface, with
pipelines, generators and a web interface. This one covers more of the Inkscape action
and extension surface and verifies each result.

If you want game-asset pipelines and a persistent Inkscape process, that project has
things this one does not.
