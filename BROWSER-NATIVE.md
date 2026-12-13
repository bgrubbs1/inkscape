# Inkscape browser build

This branch builds a candidate native WebAssembly runtime. It has **not yet
passed our browser or Copilot acceptance tests**. The existing Pages entry
still opens the earlier streamed session; this build does not replace it.

The candidate uses Inkscape 1.4.4 and the GTK Broadway in-module port from
[JakeTrock/inkscape-wasm](https://github.com/JakeTrock/inkscape-wasm/tree/66d650d438d2a42e3aa2dd865ec5c729749acce6).
Unlike remote desktop streaming, that port compiles the application and GTK
into WebAssembly. Its repository contains build scripts and patches but no
published runtime binary, so the runtime must first be compiled and tested.

Run **Build browser Inkscape** on this branch. The manual workflow uses a
standard public GitHub Actions runner, two compiler jobs, and a four-hour
timeout. It uploads a candidate and diagnostics with a three-day retention;
it does not deploy or automatically overwrite the existing website.

Local Linux usage: `EMSDK_DIR=/opt/emsdk bash tools/build-browser.sh`.

The wrapper retains the upstream source pin, includes Inkscape's license,
and produces checksums. Its build changes remove the author's machine-specific
SDK path, limit compiler concurrency, and build the required pthread supplement
before the other libraries. Dependency versions remain those in the pinned
port. No runtime parity, reproducibility, or production-readiness is claimed.

Acceptance requires the real GUI, approved Copilot edits and actual image
results, SVG save/reopen, and persistence after a full browser reload. Python
extensions, PDF import, printing and other desktop integrations are excluded
from the upstream port and must not be advertised as supported.
