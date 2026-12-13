# Inkscape browser build

Inkscape 1.4.4 and GTK are compiled to WebAssembly using the pinned [JakeTrock browser port](https://github.com/JakeTrock/inkscape-wasm/tree/66d650d438d2a42e3aa2dd865ec5c729749acce6). GTK Broadway transports drawing and input in memory inside the application module. There is no remote application host or desktop stream.

The [successful build](https://github.com/bgrubbs1/inkscape/actions/runs/49129600332) used Emscripten 6.0.6 and the source changes at `32d5ab1`. Original artifact checksums passed. Exact compiled file fingerprints are in [build.json](native/verification/build.json); source versions are in `native/manifest.txt`. The compiled runtime is included in `native/` so opening the published site needs no local build.

The real native GUI, official personal Copilot photo import and native actions, editable SVG creation, actual window screenshots, save/change/reopen and full browser reload persistence passed the named tests in [browser-status.json](native/verification/browser-status.json). This establishes those paths only, not complete runtime parity or production readiness.

Local Linux build usage: `EMSDK_DIR=/opt/emsdk bash tools/build-browser.sh`.

The manual **Build browser Inkscape** workflow uses a standard public GitHub Actions runner, two compiler jobs and a four-hour timeout. It uploads a candidate and diagnostics with three-day retention. It does not automatically replace the published runtime. The wrapper retains the upstream source pin, licenses and checksums, removes machine-specific SDK paths and builds dependencies in order. Browser bridge integration is in `tools/integrate-browser.py`.

Python extensions, PDF import, printing and desktop integrations are excluded by the upstream port. Review the pinned source and licenses before redistributing a modified binary. No phone, dimensional accuracy, cross-device storage synchronization or full feature parity claim is made.
