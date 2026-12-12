"""Inkscape extension bridge — run the 157 bundled extensions HEADLESSLY.

Why this exists
---------------
Calling an extension as an Inkscape *action*
(`--actions="org.inkscape.filter.jitter-nodes"`) is found but **silently does nothing**.
No error, no change. That is the worst failure mode there is.

Extensions are Python scripts. Called directly, they work:

    PYTHONPATH=<ext_dir>  <inkscape's own python.exe>  <ext_dir>/jitternodes.py \
        --id=p1 --radiusx=18 in.svg > out.svg

Two rules, both discovered the hard way:
  1. It MUST be Inkscape's bundled python.exe. The system Python dies with
     `ModuleNotFoundError: No module named 'tinycss2'` — inkex needs Inkscape's own deps.
  2. PYTHONPATH must point at the extensions folder so `import inkex` resolves.

The parameter schema for each extension comes from its .inx file.
"""
import glob
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET

INX_NS = "{http://www.inkscape.org/namespace/inkscape/extension}"

CANDIDATE_DIRS = [
    r"C:\Program Files\Inkscape\share\inkscape\extensions",
    r"C:\Program Files (x86)\Inkscape\share\inkscape\extensions",
    os.path.expandvars(r"%APPDATA%\inkscape\extensions"),
    "/usr/share/inkscape/extensions",
    "/usr/local/share/inkscape/extensions",
    os.path.expanduser("~/.config/inkscape/extensions"),
]
CANDIDATE_PY = [
    r"C:\Program Files\Inkscape\bin\python.exe",
    r"C:\Program Files (x86)\Inkscape\bin\python.exe",
]


def find_ext_dir():
    env = os.environ.get("INKSCAPE_EXTENSIONS")
    if env and os.path.isdir(env):
        return env
    for d in CANDIDATE_DIRS:
        if os.path.isdir(d) and glob.glob(os.path.join(d, "*.inx")):
            return d
    return None


def find_ext_python(ink_bin=None):
    """Inkscape's bundled interpreter — REQUIRED, the system one will not do."""
    env = os.environ.get("INKSCAPE_PYTHON")
    if env and os.path.exists(env):
        return env
    if ink_bin:
        cand = os.path.join(os.path.dirname(ink_bin), "python.exe")
        if os.path.exists(cand):
            return cand
    for p in CANDIDATE_PY:
        if os.path.exists(p):
            return p
    return sys.executable          # on Linux the system python usually has inkex


EXT_DIR = find_ext_dir()


# ─────────────────────── .inx parsing ───────────────────────

def _params(node, out, page=None):
    """Walk <param> recursively; notebooks nest pages inside a param."""
    for p in node:
        tag = p.tag.replace(INX_NS, "")
        if tag == "page":
            _params(p, out, p.get("name"))
            continue
        if tag != "param":
            _params(p, out, page)
            continue
        ptype = p.get("type", "string")
        if ptype == "notebook":
            _params(p, out, page)
            continue
        rec = {"name": p.get("name"), "type": ptype,
               "label": (p.get("gui-text") or "").strip()}
        if p.get("min") is not None:
            rec["min"] = p.get("min")
        if p.get("max") is not None:
            rec["max"] = p.get("max")
        default = (p.text or "").strip()
        opts = [o.get("value") for o in p if o.tag.replace(INX_NS, "") == "option"]
        if opts:
            rec["options"] = opts
            if not default:
                default = opts[0]
        if default:
            rec["default"] = default
        if page:
            rec["page"] = page
        out.append(rec)


def parse_inx(path):
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError:
        return None
    script = root.find(f"{INX_NS}script/{INX_NS}command")
    if script is None or not (script.text or "").strip().endswith(".py"):
        return None
    name_el = root.find(f"{INX_NS}name")
    id_el = root.find(f"{INX_NS}id")
    params = []
    _params(root, params)
    eff = root.find(f"{INX_NS}effect")
    submenu = ""
    obj_types = []
    if eff is not None:
        sm = eff.find(f"{INX_NS}effects-menu/{INX_NS}submenu")
        if sm is not None:
            submenu = sm.get("name", "")
        for ot in eff.findall(f"{INX_NS}object-type"):
            if (ot.text or "").strip():
                obj_types.append(ot.text.strip())
    return {
        "id": (id_el.text or "").strip() if id_el is not None else "",
        "name": (name_el.text or "").strip() if name_el is not None else "",
        "script": script.text.strip(),
        "menu": submenu,
        "object_types": obj_types,
        "inx": os.path.basename(path),
        "params": [p for p in params if p.get("name") and p["type"] != "description"],
    }


_CACHE = None


def catalogue():
    global _CACHE
    if _CACHE is not None:
        return _CACHE
    out = {}
    if EXT_DIR:
        for f in sorted(glob.glob(os.path.join(EXT_DIR, "*.inx"))):
            rec = parse_inx(f)
            if rec and rec["id"]:
                out[rec["id"]] = rec
    _CACHE = out
    return out


def resolve(target):
    """Accept an extension id, a script filename, or a fuzzy name."""
    cat = catalogue()
    if target in cat:
        return cat[target]
    t = target.lower().replace("-", "_")
    for r in cat.values():
        if r["script"].lower() == target.lower() or \
           r["script"].lower() == target.lower() + ".py" or \
           r["id"].lower().replace("-", "_") == t:
            return r
    hits = [r for r in cat.values()
            if t in r["id"].lower().replace("-", "_") or t in r["name"].lower()]
    return hits[0] if len(hits) == 1 else None


# ─────────────────────── running one ───────────────────────

def run_extension(target, input_path, output_path, params=None, object_ids=None,
                  ink_bin=None, timeout=300):
    if not EXT_DIR:
        return {"success": False, "error": "extensions folder not found; set INKSCAPE_EXTENSIONS"}
    rec = resolve(target)
    if not rec:
        near = [r["id"] for r in catalogue().values()
                if target.lower().replace("-", "_")[:6] in r["id"].lower().replace("-", "_")][:6]
        return {"success": False,
                "error": f"extension '{target}' not found." +
                         (f" Close matches: {', '.join(near)}" if near else ""),
                "hint": "use operation='list' to browse"}

    script = os.path.join(EXT_DIR, rec["script"])
    if not os.path.exists(script):
        return {"success": False, "error": f"script missing: {script}"}

    # warn early when the extension wants a path but was handed a shape
    warn = None
    want = set(rec.get("object_types") or [])
    if want and "all" not in want and object_ids:
        try:
            import xml.etree.ElementTree as _ET
            _r = _ET.parse(input_path).getroot()
            wrong = []
            for _el in _r.iter():
                if _el.get("id") in set(object_ids):
                    _t = _el.tag.split("}")[-1]
                    if _t not in want and not (_t == "path" and "path" in want):
                        wrong.append(f"{_el.get('id')}=<{_t}>")
            if wrong:
                warn = (f"{rec['id']} declares object-type {sorted(want)} but you passed "
                        f"{', '.join(wrong)}. Inkscape would skip these. "
                        f"Run path_convert kind='object-to-path' first.")
        except Exception:
            pass

    py = find_ext_python(ink_bin)
    known = {p["name"] for p in rec["params"]}
    argv = [py, script]
    for k, v in (params or {}).items():
        if known and k not in known:
            return {"success": False,
                    "error": f"'{k}' is not a parameter of {rec['id']}",
                    "valid_params": sorted(known)}
        if isinstance(v, bool):
            v = "true" if v else "false"
        argv.append(f"--{k}={v}")
    for oid in (object_ids or []):
        argv.append(f"--id={oid}")
    argv.append(os.path.abspath(input_path))

    env = dict(os.environ)
    env["PYTHONPATH"] = EXT_DIR + os.pathsep + env.get("PYTHONPATH", "")
    env["PYTHONIOENCODING"] = "utf-8"
    try:
        r = subprocess.run(argv, capture_output=True, timeout=timeout, env=env,
                           cwd=EXT_DIR)
    except subprocess.TimeoutExpired:
        return {"success": False, "error": f"extension timed out after {timeout}s "
                                           f"(it may be waiting on a GUI dialog)"}
    err = r.stderr.decode("utf-8", "replace").strip()
    out = r.stdout
    if r.returncode != 0 or not out.lstrip().startswith(b"<"):
        base = err[:1200] or f"exit {r.returncode}, no SVG on stdout"
        # The object-type mismatch is the usual cause of a silent empty result,
        # so surface it as the error rather than burying it as a side note.
        return {"success": False,
                "error": (warn + f" (extension reported: {base})") if warn else base,
                "object_type_warning": warn,
                "command": " ".join(argv[1:])}
    with open(output_path, "wb") as fh:
        fh.write(out)

    before = os.path.getsize(input_path)
    after = os.path.getsize(output_path)
    return {"success": True,
            "message": f"ran {rec['name']} ({rec['id']})",
            "output_path": output_path,
            "bytes_in": before, "bytes_out": after,
            "changed": before != after,
            "warnings": err[:600] or None,
            "object_type_warning": warn,
            "command": " ".join(argv[1:])}
