"""Direct access to Inkscape's own machinery: raw actions and bundled extensions.

These are the escape hatches. When a capability is not wrapped by a dedicated tool,
action_find locates it, action_run calls it, and extension_run reaches the 157 bundled
.inx extensions that are not actions at all.
"""

from ._base import (ACTION_REGISTRY, CRASHERS, INKSCAPE, STALE_NOTE,
                    WINDOW_ONLY, engine,
                    export_tail, fail, ok, requires, run_actions, select, tool)

EXTMOD = engine("extensions")



@tool("action_run", group="action",
      params="input_path output_path actions ignore_scope timeout",
      summary=
        "Run any raw Inkscape action chain. Checks scope first and explains precisely why "
        "an action failed: window-scoped, a dead registry entry, or a genuine typo.")
def action_run(a):
    """Escape hatch: run any action chain, with scope checking first."""
    chain = a["actions"]
    names = [c.split(":")[0].strip() for c in chain.split(";") if c.strip()]
    crash = [n for n in names if n in CRASHERS]
    if crash and not a.get("ignore_scope"):
        return fail(" ".join(CRASHERS[c] for c in crash), known_inkscape_bug=True)
    blocked = [n for n in names if n in WINDOW_ONLY]
    if blocked and not a.get("ignore_scope"):
        return fail(f"these are WINDOW-scoped and cannot run headlessly: {', '.join(blocked)}. "
                    f"They need a running Inkscape GUI (D-Bus bridge). "
                    f"Pass ignore_scope:true to try anyway.",
                    window_scoped=blocked)
    acts = [c for c in chain.split(";") if c.strip()]
    if a.get("output_path"):
        acts += export_tail(a["output_path"], plain_svg=a.get("plain_svg", True))
    good, out, e = run_actions(a["input_path"], acts, timeout=a.get("timeout", 300),
                               expect=a.get("output_path"))
    return ok("ran action chain", stdout=out[:4000], action_chain=";".join(acts)) if good \
        else fail(e, action_chain=";".join(acts))


@tool("action_find", group="action",
      params="query scope limit",
      summary=
        "Search the action registry extracted from the Inkscape source: name, scope (app "
        "= headless, win = GUI only), source file, parameter type. 348 actions, of which "
        "130 are window-scoped and can never work headlessly.")
def action_find(a):
    """Search the 348-action registry extracted from the Inkscape source."""
    q = (a.get("query") or "").lower()
    scope = a.get("scope")
    hits = []
    for n, r in sorted(ACTION_REGISTRY.items()):
        if scope and r.get("scope") != scope:
            continue
        if q and q not in n.lower() and q not in (r.get("desc", "") or "").lower():
            continue
        hits.append({"name": n, "scope": r.get("scope"), "kind": r.get("kind"),
                     "param": r.get("ptype") or None, "desc": (r.get("desc") or "")[:120]})
    return ok(f"{len(hits)} actions (app = headless, win = GUI only)",
              total_known=len(ACTION_REGISTRY), version_note=STALE_NOTE,
              actions=hits[:a.get("limit", 60)])


@tool("extension_run", group="extension",
      params="input_path output_path operation name params",
      summary=
        "Run any of the 157 bundled Inkscape EXTENSIONS headlessly - Pattern along Path, "
        "Envelope, Perspective, Jitter Nodes, gears, QR codes, isometric grids, Hershey "
        "text. operation: list | describe | run. Calling these as Inkscape actions "
        "silently does nothing; this runs the .inx scripts properly.")
def extension_run(a):
    """Run any of the 157 bundled Inkscape extensions HEADLESSLY.

    Calling them as Inkscape actions is a trap - found, but silently does nothing.
    This shells out to the .py with Inkscape's own interpreter, which works.
    """
    if EXTMOD is None or not EXTMOD.EXT_DIR:
        return fail("extensions module unavailable or extensions folder not found")
    op = a.get("operation", "list")
    cat = EXTMOD.catalogue()

    if op == "list":
        q = (a.get("query") or "").lower()
        rows = [{"id": r["id"], "name": r["name"], "menu": r["menu"],
                 "script": r["script"], "params": len(r["params"])}
                for r in cat.values()
                if not q or q in r["id"].lower() or q in r["name"].lower()
                or q in r["menu"].lower() or q in r["script"].lower()]
        rows.sort(key=lambda r: r["id"])
        return ok(f"{len(rows)} extensions", ext_dir=EXTMOD.EXT_DIR,
                  total=len(cat), extensions=rows[:a.get("limit", 80)])

    if op == "describe":
        r = EXTMOD.resolve(a.get("target", ""))
        if not r:
            return fail(f"extension '{a.get('target')}' not found; try operation='list'")
        return ok(f"{r['name']} ({r['id']})", extension=r)

    if op == "run":
        return EXTMOD.run_extension(
            a.get("target", ""), a["input_path"], a["output_path"],
            params=a.get("params") or {}, object_ids=a.get("object_ids"),
            ink_bin=INKSCAPE, timeout=a.get("timeout", 300))

    return fail("operation must be one of: list, describe, run")
