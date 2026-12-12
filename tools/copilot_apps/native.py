"""Native application jobs. Usage: python native.py --execute JOB_DIRECTORY

Scripts execute with the native application's normal user permissions. This is
not an OS sandbox. Only repository-selected scripts are accepted by the bridge;
Copilot's normal tool approval remains the execution approval.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import signal
import struct
import subprocess
import sys
import threading
import time
from uuid import uuid4

APPS = ("blender", "gimp", "inkscape")
MAX_FILE = 32 * 1024 * 1024
JOB_ID = re.compile(r"^[a-f0-9]{32}$")


def atomic_json(path, value):
    path = Path(path)
    temp = path.with_name(path.name + "." + uuid4().hex + ".tmp")
    temp.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    os.replace(temp, path)


def confined(root, value, *, exists=True):
    root = Path(root).resolve()
    if not isinstance(value, str) or not value or "\x00" in value:
        raise ValueError("Expected a repository-relative file path")
    if value.startswith(("//", "\\\\")):
        raise ValueError("Network paths are not supported")
    candidate = (root / value).resolve(strict=exists)
    if not candidate.is_relative_to(root):
        raise ValueError("Path is outside the repository")
    if exists and not candidate.is_file():
        raise ValueError("Path is not a regular file")
    return candidate


def sha256(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def executable(app):
    selected = os.environ.get("CREATIVE_" + app.upper() + "_EXE")
    if selected:
        path = Path(selected).expanduser()
        if not path.is_file():
            raise ValueError("Configured " + app + " executable does not exist")
        return str(path.resolve())
    names = {"blender": ["blender"], "gimp": ["gimp-console-3.0", "gimp-3.0", "gimp", "gimp-console-2.10"],
             "inkscape": ["inkscape.com", "inkscape"]}[app]
    for name in names:
        found = shutil.which(name)
        if found:
            return found
    if os.name == "nt":
        base = Path(os.environ.get("ProgramFiles", r"C:\Program Files"))
        patterns = {"blender": ["Blender Foundation/Blender */blender.exe"],
                    "gimp": ["GIMP 3/bin/gimp-console-3.0.exe", "GIMP 3/bin/gimp-3.0.exe", "GIMP 2/bin/gimp-console-2.10.exe"],
                    "inkscape": ["Inkscape/bin/inkscape.com", "Inkscape/bin/inkscape.exe"]}[app]
        for pattern in patterns:
            candidates = sorted(base.glob(pattern), reverse=True)
            if candidates:
                return str(candidates[0])
    raise ValueError(app + " is not installed or its executable is not configured")


def version(app):
    exe = executable(app)
    run = subprocess.run([exe, "--version"], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         timeout=20, text=True, encoding="utf-8", errors="replace")
    text = run.stdout + "\n" + run.stderr
    pattern = {"blender": r"Blender\s+(\d+\.\d+(?:\.\d+)?)",
               "gimp": r"(?:GIMP|Manipulation Program)(?: version)?\s+(\d+\.\d+(?:\.\d+)?)",
               "inkscape": r"Inkscape\s+(\d+\.\d+(?:\.\d+)?)"}[app]
    match = re.search(pattern, text, re.I)
    if not match:
        raise ValueError("Could not determine " + app + " version: " + text[:500])
    return {"app": app, "version": match.group(1), "executable": exe,
            "version_exit_code": run.returncode,
            "script_language": "svg" if app == "inkscape" else
            "scheme" if app == "gimp" and match.group(1).startswith("2.") else "python"}


def kill_owned(process):
    if process.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15)
    else:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    process.wait(timeout=15)


def bounded_run(command, *, cwd, env, log, timeout):
    flags = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else {"start_new_session": True}
    with Path(log).open("wb") as output:
        process = subprocess.Popen(command, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                                   stdout=output, stderr=subprocess.STDOUT, **flags)
        deadline = time.monotonic() + timeout
        try:
            while process.poll() is None:
                if time.monotonic() >= deadline:
                    raise TimeoutError("Native application exceeded the job deadline")
                if Path(log).stat().st_size > 4 * 1024 * 1024:
                    raise ValueError("Native application log exceeded 4 MiB")
                time.sleep(0.1)
            return process.returncode
        finally:
            kill_owned(process)


def make_job(root, app, script, input_file=None, timeout=180):
    if app not in APPS:
        raise ValueError("Unknown app")
    if isinstance(timeout, bool) or not isinstance(timeout, int) or not 10 <= timeout <= 300:
        raise ValueError("Timeout must be 10 to 300 seconds")
    root = Path(root).resolve()
    source = confined(root, script)
    if source.stat().st_size > 128 * 1024:
        raise ValueError("Script exceeds 128 KiB")
    if source.suffix.lower() not in {"blender": {".py"}, "gimp": {".py", ".scm"}, "inkscape": {".svg"}}[app]:
        raise ValueError("Script extension does not match the selected application")
    original = confined(root, input_file) if input_file else None
    if original and original.stat().st_size > MAX_FILE:
        raise ValueError("Input project exceeds 32 MiB")
    job_id = uuid4().hex
    folder = root / ".creative-runs" / job_id
    folder.mkdir(parents=True, exist_ok=False)
    (folder / "output").mkdir()
    staged = folder / ("recipe" + source.suffix.lower())
    shutil.copyfile(source, staged)
    staged_input = None
    if original:
        staged_input = folder / ("input" + original.suffix.lower())
        shutil.copyfile(original, staged_input)
    request = {"job_id": job_id, "app": app, "root": str(root), "script": staged.name,
               "script_sha256": sha256(staged), "source": str(source.relative_to(root)),
               "input": staged_input.name if staged_input else None, "timeout": timeout}
    atomic_json(folder / "request.json", request)
    atomic_json(folder / "status.json", {"job_id": job_id, "state": "queued", "app": app})
    return folder


def job_folder(root, job_id):
    if not isinstance(job_id, str) or not JOB_ID.fullmatch(job_id):
        raise ValueError("Invalid job ID")
    folder = Path(root).resolve() / ".creative-runs" / job_id
    if not folder.is_dir() or folder.is_symlink():
        raise ValueError("Job not found")
    return folder


def artifacts(folder):
    output = (Path(folder) / "output").resolve()
    found = []
    for path in output.rglob("*"):
        if path.is_symlink() or not path.resolve().is_relative_to(output):
            raise ValueError("Artifact links outside the job are not allowed")
        if not path.is_file():
            continue
        if len(found) >= 32 or not 0 < path.stat().st_size <= MAX_FILE:
            raise ValueError("Artifact size/count exceeds job limits")
        item = {"name": str(path.relative_to(output)).replace("\\", "/"),
                "bytes": path.stat().st_size, "sha256": sha256(path)}
        if path.suffix.lower() == ".png":
            with path.open("rb") as stream:
                header = stream.read(24)
            if len(header) != 24 or not header.startswith(b"\x89PNG\r\n\x1a\n"):
                raise ValueError("Invalid PNG artifact")
            item["width"], item["height"] = struct.unpack(">II", header[16:24])
        found.append(item)
    if not found:
        raise ValueError("The app produced no artifacts in CREATIVE_OUTPUT_DIR")
    return found


def execute_job(folder):
    folder = Path(folder).resolve()
    request = json.loads((folder / "request.json").read_text(encoding="utf-8"))
    if folder != job_folder(request["root"], request["job_id"]):
        raise ValueError("Invalid job directory")
    claim = folder / "claimed"
    try:
        descriptor = os.open(claim, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        os.close(descriptor)
    except FileExistsError:
        return
    state = {"job_id": request["job_id"], "app": request["app"], "state": "running"}
    atomic_json(folder / "status.json", state)
    try:
        app = request["app"]
        details = version(app)
        script = confined(folder, request["script"])
        if sha256(script) != request["script_sha256"]:
            raise ValueError("Staged script changed before execution")
        input_path = confined(folder, request["input"]) if request.get("input") else None
        out = folder / "output"
        env = dict(os.environ, CREATIVE_OUTPUT_DIR=str(out),
                   CREATIVE_INPUT_FILE=str(input_path) if input_path else "")
        exe = details["executable"]
        if app == "blender":
            wrapper = folder / "entry.py"
            wrapper.write_text("import os, runpy\nrunpy.run_path(" + repr(str(script)) +
                               ", run_name='__main__')\n", encoding="utf-8")
            command = [exe, "--background", "--factory-startup", "--disable-autoexec", "--gpu-backend", "opengl"]
            if input_path:
                command.append(str(input_path))
            command += ["--python", str(wrapper)]
        elif app == "gimp":
            command = [exe, "--no-interface", "--no-splash", "--new-instance"]
            if details["script_language"] == "scheme":
                if script.suffix != ".scm":
                    raise ValueError("GIMP 2 requires a .scm Script-Fu recipe; use the matching fixture")
                prefix = "(begin (define creative-output-dir " + json.dumps(str(out).replace("\\", "/")) + ") "
                prefix += "(define creative-input-file " + json.dumps(str(input_path).replace("\\", "/") if input_path else "") + ") "
                prefix += "(load " + json.dumps(str(script).replace("\\", "/")) + "))"
                command += ["--batch", prefix, "--batch", "(gimp-quit 0)"]
            else:
                if script.suffix != ".py":
                    raise ValueError("GIMP 3 requires a .py recipe for python-fu-eval")
                code = "import runpy; runpy.run_path(" + repr(str(script)) + ", run_name='__main__')"
                command += ["--batch-interpreter=python-fu-eval", "--batch", code, "--quit"]
        else:
            # Copilot edits normal SVG source; Inkscape verifies and renders it.
            shutil.copyfile(script, out / "project.svg")
            command = [exe, str(out / "project.svg"), "--export-type=png", "--export-filename=" + str(out / "preview.png")]
        code = bounded_run(command, cwd=folder, env=env, log=folder / "native.log", timeout=request["timeout"])
        if code:
            raise ValueError("Native application exited " + str(code))
        if app == 'gimp' and re.search(r'batch command experienced (?:an execution|a calling) error',
                                     (folder / 'native.log').read_text(encoding='utf-8', errors='replace'), re.I):
            raise ValueError('GIMP reported a batch execution error')
        result = {"job_id": request["job_id"], "app": app, "state": "complete",
                  "runtime": details, "script_sha256": request["script_sha256"],
                  "artifacts": artifacts(folder)}
        atomic_json(folder / "receipt.json", result)
        atomic_json(folder / "status.json", result)
    except Exception as exc:
        state.update(state="error", error=type(exc).__name__ + ": " + str(exc))
        log = folder / "native.log"
        if log.exists():
            with log.open("rb") as stream:
                stream.seek(max(0, log.stat().st_size - 3000))
                state["log_tail"] = stream.read(3000).decode("utf-8", errors="replace")
        atomic_json(folder / "status.json", state)


def worker(root, app):
    root = Path(root).resolve()
    queue = root / ".creative-runs"
    queue.mkdir(exist_ok=True)
    details = version(app)
    def heartbeat():
        while True:
            atomic_json(queue / (app + "-worker.json"), {"at": time.time(), "runtime": details})
            time.sleep(3)
    threading.Thread(target=heartbeat, daemon=True).start()
    while True:
        try:
            for request in queue.glob("*/request.json"):
                if request.parent.joinpath("claimed").exists():
                    continue
                try:
                    data = json.loads(request.read_text(encoding="utf-8"))
                    if data.get("app") == app:
                        execute_job(request.parent)
                except Exception as exc:
                    print(str(request.parent.name) + ': ' + str(exc), file=sys.stderr, flush=True)
        except Exception as exc:
            print(str(exc), file=sys.stderr, flush=True)
        time.sleep(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute")
    parser.add_argument("--worker", choices=APPS)
    parser.add_argument("--workspace", default=os.getcwd())
    args = parser.parse_args()
    if args.execute:
        execute_job(args.execute)
    elif args.worker:
        worker(args.workspace, args.worker)
    else:
        parser.print_help()
