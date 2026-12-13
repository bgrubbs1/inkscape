# Runtime sources and notices

Inkscape 1.4.4 is compiled with the pinned [JakeTrock browser port](https://github.com/JakeTrock/inkscape-wasm/tree/66d650d438d2a42e3aa2dd865ec5c729749acce6). The port supplies the GTK Broadway client, bridge, patches and build recipes. Source versions are in `manifest.txt`; local build changes are in `tools/build-browser.sh`. The build receipt identifies the exact successful Actions run.

`COPYING` retains the Inkscape project's licensing notice. `LICENSE` contains GNU GPL version 3. The combined Inkscape binary is GPL-3.0-or-later; individual source files and libraries retain their original notices and licenses in the linked source tree. GTK Broadway, its JavaScript client and the Emscripten runtime retain their upstream copyright notices. The public sample photo is separately attributed in `samples/README.md`.

The personal Copilot bridge and extension are separate source files in this repository. No AI service, credentials or private photos are bundled.
