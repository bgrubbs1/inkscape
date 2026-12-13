#!/usr/bin/env bash
# Usage: EMSDK_DIR=/opt/emsdk bash tools/build-browser.sh
set -euo pipefail
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BUILD_ROOT="$REPO_ROOT/.browser-build"
SOURCE_SHA=66d650d438d2a42e3aa2dd865ec5c729749acce6
: "${EMSDK_DIR:?Set EMSDK_DIR to an Emscripten 6.0.6 SDK checkout}"
export EMSDK_DIR
# emsdk's environment construction can remove legacy EMSDK_* variables.
INKSCAPE_SDK_ROOT="$EMSDK_DIR"
export INKSCAPE_SDK_ROOT
mkdir -p "$BUILD_ROOT"
if [ ! -f "$BUILD_ROOT/source.sha" ]; then
  curl --fail --location --retry 2 "https://api.github.com/repos/JakeTrock/inkscape-wasm/tarball/$SOURCE_SHA" -o "$BUILD_ROOT/source.tar.gz"
  mkdir -p "$BUILD_ROOT/source"
  tar -xzf "$BUILD_ROOT/source.tar.gz" --strip-components=1 -C "$BUILD_ROOT/source"
  printf '%s\n' "$SOURCE_SHA" > "$BUILD_ROOT/source.sha"
fi
test "$(cat "$BUILD_ROOT/source.sha")" = "$SOURCE_SHA"
python3 - "$BUILD_ROOT/source" <<'PY'
import pathlib, re, sys
root = pathlib.Path(sys.argv[1])
common = root / 'packages/common.sh'
text = common.read_text()
text = text.replace('EMSDK_DIR="/data/jake/reversing/toki/emsdk"', ': "${EMSDK_DIR:?Set EMSDK_DIR}"')
text = text.replace('EMSDK_DIR', 'INKSCAPE_SDK_ROOT')
text = text.replace("c = 'emcc'", "c = ['ccache', 'emcc']")
text = text.replace("cpp = 'em++'", "cpp = ['ccache', 'em++']")
common.write_text(text)
# The upstream author's 64-way build exceeds the standard runner's memory.
for file in (root / 'packages').glob('*.sh'):
    text = re.sub(r'-j\s*64\b', '-j 2', file.read_text())
    file.write_text(text)
icons = root / 'packages/encode-icons.py'
icons.write_text(icons.read_text().replace('max_workers=64', 'max_workers=2'))
xml = root / 'packages/libxml2.sh'
text = xml.read_text().replace('#!/bin/sh\ncase "$1" in', '#!/bin/sh\nprefix=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)\ncase "$1" in')
text = text.replace('/home/jake/reversing/inkscape/build/sysroot', '$prefix')
xml.write_text(text)
potrace = root / 'packages/potrace.sh'
potrace.write_text(potrace.read_text().replace('https://potrace.sourceforge.net/download/potrace-$VER.tar.gz', 'https://potrace.sourceforge.net/download/$VER/potrace-$VER.tar.gz'))
# App-only exports/preload flags must not contaminate CMake's dependency
# link probes. The port's global flags force bridge symbols into iconv's
# tiny test executable before GLib/GTK dependencies have been linked.
inkscape = root / 'packages/inkscape.sh'
text = inkscape.read_text().replace('-DCMAKE_EXE_LINKER_FLAGS=', '-DBROWSER_LINK_OPTIONS=')
marker = '# bridge + in-module daemon objects'
scoped = r'''cat >> "$SRC/inkscape-1.4.4/CMakeLists.txt" <<'CMAKE'
if(EMSCRIPTEN AND BROWSER_LINK_OPTIONS)
  separate_arguments(_browser_link_options NATIVE_COMMAND "${BROWSER_LINK_OPTIONS}")
  target_link_options(inkscape PRIVATE ${_browser_link_options})
endif()
CMAKE

'''
if scoped not in text:
    text = text.replace(marker, scoped + marker)
inkscape.write_text(text)
dconv = root / 'packages/dconv.sh'
text = dconv.read_text().replace('extract_auto "double-conversion-$VER.tar.gz"', 'extract_auto "v$VER.tar.gz"')
# Its CMake install provides CMake metadata, but the port consumes pkg-config.
metadata = r'''cat > "$SYSROOT/lib/pkgconfig/double-conversion.pc" <<EOF
prefix=$SYSROOT
libdir=\${prefix}/lib
includedir=\${prefix}/include
Name: double-conversion
Description: Binary-decimal conversion library
Version: $VER
Libs: -L\${libdir} -ldouble-conversion
Cflags: -I\${includedir}
EOF
'''
if metadata not in text:
    text = text.replace('wasmtest dconv', metadata + 'wasmtest dconv')
dconv.write_text(text)
pixbuf = root / 'packages/gdk-pixbuf.sh'
pixbuf.write_text(pixbuf.read_text().replace(
    '-j 2 gdk-pixbuf/libgdk_pixbuf-2.0.a',
    '-j 2 subprojects/libjpeg-turbo-2.1.2/libjpeg.a gdk-pixbuf/libgdk_pixbuf-2.0.a'))
text = pixbuf.read_text()
install = 'meson install -C "$BUILD/gdk-pixbuf" --no-rebuild'
translations = '''ninja -C "$BUILD/gdk-pixbuf" -t targets all | sed -n 's|^\\(po/.*\\.mo\\): .*|\\1|p' | xargs -r ninja -C "$BUILD/gdk-pixbuf" -j 2
'''
if translations not in text:
    pixbuf.write_text(text.replace(install, translations + install))
# The later clean-boot patch repeats five interface-signature hunks already
# applied by iface-init-signatures.patch. Keep its distinct runtime fixes.
patch = root / 'patches/gtk3/clean-boot-emscripten.patch'
sections = re.split(r'(?=^--- a/)', patch.read_text(), flags=re.M)
removed = 0
result = []
for section in sections:
    if section.startswith(('--- a/gtk/gtksettings.c\n', '--- a/gtk/gtkdialog.c\n')):
        parts = re.split(r'(?=^@@ )', section, flags=re.M)
        keep = [parts[0]]
        for hunk in parts[1:]:
            if 'iface_data' in hunk:
                removed += 1
            else:
                keep.append(hunk)
        section = ''.join(keep)
    result.append(section)
if removed not in (0, 5):
    raise RuntimeError(f'Expected five duplicate GTK interface hunks, found {removed}')
patch.write_text(''.join(result))
# Targeted library builds also need the installed gettext catalogs. GTK has
# both po/ and po-properties/ catalogs; build those without linking its tools.
for package in (root / 'packages').glob('*.sh'):
    text = package.read_text()
    def catalogs(match):
        directory = match.group(1)
        command = f'''ninja -C "{directory}" -t targets all | sed -n 's|^\\(po[^/]*/.*\\.mo\\): .*|\\1|p' | xargs -r ninja -C "{directory}" -j 2\n'''
        return command + match.group(0)
    text = re.sub(r'meson install -C "(\$BUILD/[^"\n]+)" --no-rebuild', catalogs, text)
    package.write_text(text)
PY
cd "$BUILD_ROOT/source"
# Upstream's dependency list omits this required first archive.
mkdir -p build/sysroot/lib
bash packages/pthread_supp.sh
# Cairo requires GLib; GLib requires PCRE2 and libffi. The port's Makefile
# assumes these are already cached and otherwise builds incompatible fallbacks.
for package in zlib libpng freetype expat fontconfig pixman fribidi harfbuzz \
  pcre2 libffi glib cairo pango gdk-pixbuf atk gtk3 sigcpp glibmm cairomm \
  pangomm atkmm gtkmm libxml2 libxslt gsl dconv lcms2 boost libgc potrace lib2geom; do
  bash "packages/$package.sh"
done
trap 'if [ -f build/inkscape/CMakeFiles/CMakeConfigureLog.yaml ]; then cp build/inkscape/CMakeFiles/CMakeConfigureLog.yaml build/logs/inkscape-cmake-configure.yaml; fi' EXIT
bash packages/inkscape.sh
test -s build/harness/inkscape.wasm
test -s build/harness/inkscape.data
test -s build/harness/inkscape.js
mkdir -p "$REPO_ROOT/browser-build-artifact"
cp -R build/harness/. "$REPO_ROOT/browser-build-artifact/"
python3 "$REPO_ROOT/tools/integrate-browser.py" "$REPO_ROOT/browser-build-artifact"
cp build/manifest.txt "$REPO_ROOT/browser-build-artifact/"
cp build/src/inkscape-1.4.4/COPYING "$REPO_ROOT/browser-build-artifact/"
printf '%s\n' "https://github.com/JakeTrock/inkscape-wasm/tree/$SOURCE_SHA" > "$REPO_ROOT/browser-build-artifact/SOURCE.txt"
(cd "$REPO_ROOT/browser-build-artifact" && sha256sum ./* > SHA256SUMS)
