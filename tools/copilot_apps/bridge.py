"""Copilot stdio MCP bridge. Usage: python bridge.py --app blender --workspace .

No model API, network listener or credentials are used here.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from native import APPS, MAX_FILE, confined, job_folder, make_job, version

VERSION = "1.0.0"
MAX_MESSAGE = 256 * 1024


class Bridge:
    def __init__(self, root, app, mode="direct"):
        self.root = Path(root).resolve()
        self.app = app
        self.mode = mode

    def tools(self):
        def tool(suffix, description, properties=None, required=None, writes=False):
            return {"name": self.app + "_" + suffix, "description": description,
                    "inputSchema": {"type": "object", "properties": properties or {},
                                    "required": required or [], "additionalProperties": False},
                    "annotations": {"readOnlyHint": not writes, "destructiveHint": writes,
                                    "openWorldHint": writes}}
        return [
            tool("status", "Inspect the actual app version and runtime before choosing a recipe. "
                 "GIMP 2 uses Scheme; GIMP 3 uses Python. No model or credential is configured by this server."),
            tool("run_script", "Run a repository recipe using the real native app. Blender accepts .py, "
                 "GIMP 2 .scm, GIMP 3 .py, and Inkscape .svg. Recipes use CREATIVE_OUTPUT_DIR and "
                 "CREATIVE_INPUT_FILE environment variables; GIMP 2 gets creative-output-dir and "
                 "creative-input-file Scheme variables. Inputs are copied and each run has a new output "
                 "folder. A recipe has the application's normal user permissions, NOT an OS sandbox. "
                 "Review the script and retain normal Copilot tool approval. The tool returns a job ID; "
                 "poll job_status, then use preview to inspect a PNG before reporting success.",
                 {"script": {"type": "string"}, "input_file": {"type": "string"},
                  "timeout": {"type": "integer", "minimum": 10, "maximum": 300, "default": 180}},
                 ["script"], writes=True),
            tool("job_status", "Read native job completion, errors and hashed artifacts. A queued/running "
                 "job is not a completed edit. On failure inspect log_tail before deciding what to fix.",
                 {"job_id": {"type": "string", "pattern": "^[a-f0-9]{32}$"}}, ["job_id"]),
            tool("preview", "Read a completed job's PNG as an MCP image for visual inspection. "
                 "This does not establish engineering dimensional accuracy.",
                 {"job_id": {"type": "string", "pattern": "^[a-f0-9]{32}$"},
                  "name": {"type": "string", "default": "preview.png"}}, ["job_id"]),
        ]

    def status(self):
        if self.mode == "queue":
            path = self.root / ".creative-runs" / (self.app + "-worker.json")
            if not path.is_file():
                raise ValueError("The app container worker has not started")
            data = json.loads(path.read_text(encoding="utf-8"))
            if time.time() - data["at"] > 15:
                raise ValueError("The app worker heartbeat is stale; inspect the desktop container logs")
            details = data["runtime"]
        else:
            details = version(self.app)
        return {"bridge_version": VERSION, "mode": self.mode, "runtime": details,
                "workspace": str(self.root), "normal_copilot_approval_required": True}

    def call(self, name, arguments):
        spec = next((item for item in self.tools() if item["name"] == name), None)
        if spec is None or not isinstance(arguments, dict):
            raise ValueError("Unknown tool or invalid arguments")
        schema = spec["inputSchema"]
        if set(arguments) - set(schema["properties"]) or set(schema["required"]) - set(arguments):
            raise ValueError("Unexpected or missing tool arguments")
        suffix = name.removeprefix(self.app + "_")
        if suffix == "status":
            return self.status()
        if suffix == "run_script":
            self.status()  # Fail before creating work if its runtime is unavailable.
            if self.app == "inkscape" and arguments.get("input_file"):
                raise ValueError("Edit the repository SVG and pass it as script for Inkscape")
            folder = make_job(self.root, self.app, arguments["script"], arguments.get("input_file"),
                              arguments.get("timeout", 180))
            if self.mode == "direct":
                flags = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else {"start_new_session": True}
                with (folder / "worker.log").open("wb") as output:
                    subprocess.Popen([sys.executable, str(Path(__file__).with_name("native.py")),
                                      "--execute", str(folder)], cwd=self.root,
                                     stdin=subprocess.DEVNULL, stdout=output, stderr=subprocess.STDOUT, **flags)
            return {"job_id": folder.name, "state": "queued", "output_directory":
                    str(folder.relative_to(self.root) / "output"), "next_tool": self.app + "_job_status"}
        folder = job_folder(self.root, arguments["job_id"])
        state = json.loads((folder / "status.json").read_text(encoding="utf-8"))
        if state.get("app") != self.app:
            raise ValueError("This job belongs to another application")
        if suffix == "job_status":
            if state["state"] in {"queued", "running"}:
                request = json.loads((folder / "request.json").read_text(encoding="utf-8"))
                if time.time() - (folder / "request.json").stat().st_mtime > request["timeout"] + 45:
                    return dict(state, state="unavailable", error="Job has no completion receipt; inspect worker.log before retrying")
            return state
        if state["state"] != "complete":
            raise ValueError("A preview is available only after a completed job")
        name = arguments.get("name", "preview.png")
        entry = next((item for item in state["artifacts"] if item["name"] == name), None)
        if entry is None or not name.lower().endswith(".png"):
            raise ValueError("That PNG is not in the job receipt")
        path = confined(folder / "output", name)
        if path.stat().st_size > min(MAX_FILE, 8 * 1024 * 1024):
            raise ValueError("Preview exceeds 8 MiB")
        from native import sha256
        if sha256(path) != entry["sha256"]:
            raise ValueError("Preview changed after the native job completed")
        return [{"type": "image", "mimeType": "image/png",
                 "data": base64.b64encode(path.read_bytes()).decode("ascii")}]


def serve(bridge, source, target):
    for raw in iter(lambda: source.readline(MAX_MESSAGE + 1), b""):
        request_id = None
        try:
            if len(raw) > MAX_MESSAGE:
                raise ValueError("MCP message exceeds 256 KiB")
            message = json.loads(raw)
            if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
                raise ValueError("Invalid JSON-RPC request")
            request_id = message.get("id")
            method = message.get("method")
            if method in {"notifications/initialized", "notifications/cancelled"}:
                continue
            if request_id is None:
                continue
            if method == "initialize":
                supported = {"2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25"}
                requested = message.get("params", {}).get("protocolVersion")
                result = {"protocolVersion": requested if requested in supported else "2025-11-25",
                          "capabilities": {"tools": {"listChanged": False}},
                          "serverInfo": {"name": "creative-" + bridge.app, "version": VERSION}}
            elif method == "ping":
                result = {}
            elif method == "tools/list":
                result = {"tools": bridge.tools()}
            elif method == "tools/call":
                params = message.get("params", {})
                try:
                    value = bridge.call(params.get("name"), params.get("arguments", {}))
                    result = {"content": value if isinstance(value, list) else
                              [{"type": "text", "text": json.dumps(value, allow_nan=False)}], "isError": False}
                except Exception as exc:
                    result = {"content": [{"type": "text", "text": type(exc).__name__ + ": " + str(exc)}], "isError": True}
            else:
                response = {"jsonrpc": "2.0", "id": request_id,
                            "error": {"code": -32601, "message": "Method not found"}}
                target.write((json.dumps(response) + "\n").encode()); target.flush()
                continue
            response = {"jsonrpc": "2.0", "id": request_id, "result": result}
        except Exception as exc:
            response = {"jsonrpc": "2.0", "id": request_id,
                        "error": {"code": -32600, "message": str(exc)}}
        target.write((json.dumps(response, allow_nan=False) + "\n").encode("utf-8"))
        target.flush()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--app", choices=APPS, required=True)
    parser.add_argument("--workspace", default=os.getcwd())
    parser.add_argument("--mode", choices=("direct", "queue"), default=os.environ.get("CREATIVE_RUNTIME_MODE", "direct"))
    args = parser.parse_args()
    serve(Bridge(args.workspace, args.app, args.mode), sys.stdin.buffer, sys.stdout.buffer)


if __name__ == "__main__":
    main()
