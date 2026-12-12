"""Server health, configuration and self-test.

`server_info operation='selftest'` is the closest thing this project has to a test
suite, and it deliberately exercises BOTH execution paths -- a real Inkscape action
chain and the pure-Python engines -- because those fail in completely different ways.
Run it first whenever anything behaves oddly.
"""
import os
import shutil
import subprocess
import sys
import tempfile

from .. import toolkit
from ..config import ACTIONS_DB, INKSCAPE, SERVER_NAME, SERVER_VERSION
from ..runner import export_tail, get_backend, run_actions, select
from ..schema import unknown_params
from ._base import ACTION_REGISTRY, STALE_NOTE, WINDOW_ONLY, engine, fail, ok, tool

#: Engines the server expects to have available, in load order.
ENGINE_NAMES = ("extensions", "filters", "geometry", "svgdoc", "artistic", "document",
                "optimize", "validate", "animate", "analyze", "canvas")


def _engine_status():
    return {name: engine(name) is not None for name in ENGINE_NAMES}


def _inkscape_version():
    if not INKSCAPE:
        return None
    try:
        out = subprocess.run([INKSCAPE, "--version"], capture_output=True, text=True,
                             timeout=30).stdout.strip()
        return out.splitlines()[0] if out else None
    except (OSError, subprocess.SubprocessError, IndexError) as ex:
        return f"could not read version: {ex}"


def _status():
    engines = _engine_status()
    from .. import tools as tools_pkg
    return ok(
        f"{SERVER_NAME} v{SERVER_VERSION}",
        server_name=SERVER_NAME,
        server_version=SERVER_VERSION,
        inkscape_binary=INKSCAPE or "NOT FOUND",
        inkscape_version=_inkscape_version(),
        python=sys.version.split()[0],
        platform=sys.platform,
        execution_backend=get_backend().name,
        tools=len(toolkit.REGISTRY),
        tool_groups={g: len(n) for g, n in toolkit.groups().items()},
        actions_known=len(ACTION_REGISTRY),
        actions_app_scoped=len(ACTION_REGISTRY) - len(WINDOW_ONLY),
        actions_window_only=len(WINDOW_ONLY),
        engines_loaded=engines,
        engines_missing=[k for k, v in engines.items() if not v] or None,
        tool_modules_failed=dict(tools_pkg.FAILED) or None,
        stale_note=STALE_NOTE,
        env={"INKSCAPE_BIN": os.environ.get("INKSCAPE_BIN"),
             "INKSCAPE_SRC": os.environ.get("INKSCAPE_SRC")})


def _diagnostics():
    from .. import tools as tools_pkg
    problems = []
    if not INKSCAPE:
        problems.append(
            "Inkscape binary not found. Set INKSCAPE_BIN to the full path of "
            "inkscape.exe (Windows) or the inkscape binary. Pure-Python tools "
            "(svg_optimize, svg_validate, svg_analyze, svg_animate) still work.")
    if not ACTION_REGISTRY:
        problems.append(
            f"action registry is empty or unreadable at {ACTIONS_DB}. Scope checking "
            f"and action_find are disabled. Re-run scripts/extract_actions.py against "
            f"an Inkscape source checkout.")
    for name, loaded in _engine_status().items():
        if not loaded:
            problems.append(f"engine '{name}' failed to import; the tools that depend "
                            f"on it will report unavailable.")
    for mod, err in tools_pkg.FAILED.items():
        problems.append(f"tool module '{mod}' failed to load: {err}")
    bad_params = unknown_params()
    if bad_params:
        problems.append(f"tools declare parameters missing from the schema table: "
                        f"{bad_params}. Add them to inkscape_mcp/schema.py PARAMS.")
    if STALE_NOTE:
        problems.append(STALE_NOTE)
    if problems:
        return fail(f"{len(problems)} problem(s) found", problems=problems)
    return ok("no problems detected",
              checks_run=4 + len(ENGINE_NAMES) + len(toolkit.REGISTRY))


SELFTEST_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100" '
    'viewBox="0 0 100 100">'
    '<rect id="a" x="10" y="10" width="40" height="40" style="fill:#3366cc"/>'
    '<circle id="b" cx="60" cy="60" r="20" style="fill:#cc3366"/>'
    '</svg>')


def _selftest(require_inkscape=False):
    """Round-trip a real document through both execution paths.

    A check has three outcomes, not two. Without an Inkscape binary the two
    action-based checks are SKIPPED, not failed -- that distinction is what lets CI
    run this on a runner where installing Inkscape failed, and still catch a genuine
    regression in the Python engines. Pass require_inkscape=True to turn a skip into
    a failure.
    """
    results = []

    def check(name, passed, detail=None, skipped=False):
        results.append({"check": name, "passed": bool(passed) and not skipped,
                        "skipped": bool(skipped), "detail": detail})

    # Registry integrity needs no Inkscape and no temp files.
    bad = unknown_params()
    check("tool schemas resolve", not bad, str(bad) if bad else
          f"{len(toolkit.REGISTRY)} tools, all parameters known")

    tmp = tempfile.mkdtemp(prefix="inkscape_mcp_server_selftest_")
    try:
        src = os.path.join(tmp, "st.svg")
        with open(src, "w", encoding="utf-8") as fh:
            fh.write(SELFTEST_SVG)

        if INKSCAPE:
            png = os.path.join(tmp, "st.png")
            good, _out, err = run_actions(
                src, ["export-dpi:96", "export-type:png"]
                + export_tail(png, plain_svg=False), expect=png)
            check("inkscape png export", good, None if good else err)

            uni = os.path.join(tmp, "st_union.svg")
            good, _out, err = run_actions(
                src, [select(["a", "b"]), "object-to-path", "path-union"]
                + export_tail(uni), expect=uni)
            check("boolean union via object-to-path chain", good,
                  None if good else err)
        else:
            note = "no Inkscape binary on PATH; set INKSCAPE_BIN"
            for name in ("inkscape png export",
                         "boolean union via object-to-path chain"):
                check(name, False, note, skipped=not require_inkscape)

        opt = engine("optimize")
        if opt:
            r = opt.optimize(src, os.path.join(tmp, "st_opt.svg"))
            check("python optimiser", r.get("success"),
                  r.get("message") or r.get("error"))
        val = engine("validate")
        if val:
            r = val.validate(src, "validate")
            check("validator", r.get("success"), r.get("message"))
        ana = engine("analyze")
        if ana:
            r = ana.analyze(src, "quality")
            check("analyser", r.get("success"), r.get("message"))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    passed = sum(1 for r in results if r["passed"])
    skipped = sum(1 for r in results if r["skipped"])
    failed = sum(1 for r in results if not r["passed"] and not r["skipped"])
    total = len(results)
    summary = f"self-test: {passed}/{total} passed"
    if skipped:
        summary += f", {skipped} skipped"
    if failed:
        summary += f", {failed} FAILED"
    builder = ok if failed == 0 else fail
    return builder(summary, checks=results, passed=passed, skipped=skipped,
                   failed=failed, backend=get_backend().name,
                   inkscape=INKSCAPE or None)


def _help():
    by_group = {}
    for name, names in toolkit.groups().items():
        by_group[name] = {n: toolkit.get(n).summary.split(".")[0] + "." for n in names}
    return ok(f"{len(toolkit.REGISTRY)} tools in {len(by_group)} groups",
              groups=by_group)


OPERATIONS = ("status", "version", "config", "diagnostics", "selftest", "help")


@tool("server_info", group="server",
      params="operation require_inkscape",
      summary=
        "Server health and self-check. operation: status | version | config | "
        "diagnostics | selftest | help. selftest round-trips a real document through "
        "both Inkscape and the pure-Python path. Run this FIRST when anything behaves "
        "oddly.")
def server_info(a):
    op = a.get("operation", "status")
    if op in ("status", "version", "config"):
        return _status()
    if op == "diagnostics":
        return _diagnostics()
    if op == "selftest":
        return _selftest(bool(a.get("require_inkscape")))
    if op == "help":
        return _help()
    return fail(f"unknown operation '{op}'. Use: {', '.join(OPERATIONS)}")
