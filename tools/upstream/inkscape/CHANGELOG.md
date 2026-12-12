# Changelog

All notable changes to this project are documented here.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [2.2.0] - 2026-08-29

### Added
- `pyproject.toml`, so the server installs with `pip` and exposes an
  `inkscape-mcp-server` console script. Runtime dependencies remain empty.
- `inkscape_mcp/__main__.py`, giving installed copies and `python -m inkscape_mcp`
  the same entry point as `server.py`.
- Continuous integration: the self-test on Linux, macOS and Windows across
  Python 3.9–3.13; a second pass with a real Inkscape on Linux and Windows; and a
  build-and-install job that verifies the action registry survives packaging.
- `--require-inkscape` flag that turns a skipped Inkscape check into a failure.

### Changed
- The self-test now reports three outcomes. Without an Inkscape binary the two
  action-backed checks are skipped rather than failed, so the pure-Python half can
  be verified anywhere.
- `server.py` reduced to a thin entry point that delegates to the package.
- Documentation restructured: this changelog replaces the previous progress notes,
  and the roadmap moved into the README.

## [2.1.0] - 2026-08-27

### Changed
- Tools renamed from the `ink_*` prefix to `<group>_<action>`, across eight groups:
  `path`, `object`, `document`, `svg`, `export`, `action`, `extension`, `server`.
- Layered architecture. Protocol handling, the tool registry, tool adapters, the
  Inkscape runner and the engines are now separate layers, each replaceable without
  disturbing the others.
- Tools register through a `@tool` decorator; there is no central list to maintain.
- Each tool advertises only the parameters it reads, replacing the single union
  schema previously shared by every tool.
- Inkscape invocation moved behind a swappable `Backend`, so a future persistent
  shell mode requires no change to any tool.

### Added
- `SILENT_NOOPS` and `DEAD_ENTRIES` tables, so an Inkscape action that is known to
  do nothing, or to be absent from the binary, produces an error naming the working
  alternative.
- Tool-schema integrity check in the self-test.

## [2.0.0] - 2026-08-27

### Added
- `svg_optimize`: prunes unreferenced defs, strips editor metadata, drops empty
  groups, rounds coordinates and minifies. Implemented in Python because Inkscape's
  `vacuum-defs` does nothing headlessly.
- `svg_validate`: viewBox, paint, size and web audits, plus whole-directory packs.
  Paint detection reads `style`, presentation attributes and inherited paint.
- `svg_animate`: SMIL and CSS animation applied to existing objects by id.
- `svg_analyze`: statistics, structure, dimensions and a weighted quality score.
- `export_batch`: every layer to its own file, or one document at several DPIs.
- `server_info`: status, diagnostics and a self-test covering both execution paths.
- `document_edit area="canvas"`: fit-to-drawing, resize, viewBox and unit conversion.

### Fixed
- Coordinate rounding no longer corrupts hex colours (`#000` became `#0`).
- Canvas fitting uses `page-fit-to-selection`, which returns true curve bounds,
  instead of attribute arithmetic that crops Bézier curves.

## [1.0.0] - 2026-08-27

Initial version. 17 tools, standard library only.

- Boolean operations with automatic `object-to-path` and pairwise chaining.
- Path conversion, transforms, arrangement and arbitrary attribute or property setting.
- Export with output verification, and a render tool that returns the image.
- 157 bundled Inkscape extensions and 212 preset filters, headlessly.
- Eight live path effects with defaults taken from Inkscape's own source.
- Offset/inset, fillet, chamfer, powerstroke, taper and radial repeat.
- Layers, gradients including mesh, multipage and node-level path editing.
- A 348-action registry with scope, so window-only actions are reported rather than
  failing silently.

[2.2.0]: https://github.com/code-and-crypto/inkscape-mcp-server/releases/tag/v2.2.0
[2.1.0]: https://github.com/code-and-crypto/inkscape-mcp-server/releases/tag/v2.1.0
[2.0.0]: https://github.com/code-and-crypto/inkscape-mcp-server/releases/tag/v2.0.0
[1.0.0]: https://github.com/code-and-crypto/inkscape-mcp-server/releases/tag/v1.0.0
