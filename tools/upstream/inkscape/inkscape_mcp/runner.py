"""The single place Inkscape is invoked, and the checks that make it trustworthy.

WHY A BACKEND ABSTRACTION
-------------------------
Today every call spawns a fresh Inkscape process. That is correct but slow: a batch of
twenty layer exports pays process startup twenty times.

Inkscape also has a `--shell` mode that keeps one process alive across chains. Swapping
to it is the top roadmap item, and it must not require touching 23 tools. So execution
goes through a Backend object with one method. `SubprocessBackend` is the default;
a future `ShellBackend` implements the same method and is installed with
`set_backend()`. Nothing above this file changes.

THE FOUR CHECKS
---------------
Inkscape exits 0 when an action does not exist. It also exits 0 after writing nothing.
Any wrapper that trusts the exit code reports success for work that never happened --
the defect this whole project exists to avoid. So every run is checked for:

  1. the input actually existing (a missing input means an earlier step failed)
  2. `could not find action for:` on stderr, with a specific explanation
  3. the expected output existing and being non-empty
  4. the expected output having a FRESH mtime -- a stale file from a previous run
     otherwise makes a failed export look successful
"""
import os
import re
import subprocess

from .actions import explain_unknown
from .config import INKSCAPE, SERVER_NAME

_UNKNOWN_ACTION = re.compile(r"could not find action for: (\S+)")


class Result:
    """Outcome of one Inkscape invocation."""

    __slots__ = ("ok", "stdout", "stderr", "error")

    def __init__(self, ok, stdout="", stderr="", error=""):
        self.ok = ok
        self.stdout = stdout
        self.stderr = stderr
        self.error = error

    def __iter__(self):
        """Unpack as `good, out, err` -- the shape engines already expect."""
        return iter((self.ok, self.stdout, self.error or self.stderr))


class Backend:
    """Runs an action chain against a document. Implement `execute` to add one."""

    name = "abstract"

    def execute(self, input_path, chain, timeout):
        """Return (returncode, stdout, stderr). Raise TimeoutError on timeout."""
        raise NotImplementedError

    def close(self):
        """Release anything held. A no-op for stateless backends."""


class SubprocessBackend(Backend):
    """One `inkscape` process per chain. Stateless, and cannot be poisoned by a
    previous chain -- which is why it stays the default until shell mode has a
    proven timeout-and-restart path."""

    name = "subprocess"

    def execute(self, input_path, chain, timeout):
        cmd = [INKSCAPE, f"--app-id-tag={SERVER_NAME}",
               os.path.abspath(input_path), f"--actions={chain}"]
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout,
                                  encoding="utf-8", errors="replace")
        except subprocess.TimeoutExpired:
            raise TimeoutError(f"timed out after {timeout}s")
        return proc.returncode, proc.stdout or "", proc.stderr or ""


_backend = SubprocessBackend()


def set_backend(backend):
    """Install a different execution backend. Returns the previous one."""
    global _backend
    previous, _backend = _backend, backend
    return previous


def get_backend():
    return _backend


def run_actions(input_path, actions, timeout=180, expect=None):
    """Run one action chain, verified.

    `expect` is an output path that MUST exist, be non-empty, and be freshly written
    afterwards. Pass it whenever the chain is supposed to produce a file -- without
    it, a silent failure is indistinguishable from success.

    Returns a Result, which also unpacks as `good, stdout, error`.
    """
    if not INKSCAPE:
        return Result(False, error="Inkscape not found. Set INKSCAPE_BIN to the full "
                                   "path of the inkscape binary.")
    if not os.path.exists(input_path):
        return Result(False, error=f"input file does not exist: {input_path}. "
                                   f"An earlier step in the chain probably failed.")

    before = os.path.getmtime(expect) if (expect and os.path.exists(expect)) else None
    chain = ";".join(a for a in actions if a)

    try:
        code, out, err = _backend.execute(input_path, chain, timeout)
    except TimeoutError as ex:
        return Result(False, error=str(ex))
    except OSError as ex:
        return Result(False, error=f"could not run Inkscape: {ex}")

    # Check 2: unknown actions. Inkscape reports these on stderr and still exits 0.
    unknown = _UNKNOWN_ACTION.findall(err)
    if unknown:
        return Result(False, out, err,
                      " ".join(explain_unknown(u) for u in unknown))

    if code != 0:
        return Result(False, out, err, err.strip() or f"inkscape exited {code}")

    if expect is not None:
        tail = err[-300:].strip()
        if not os.path.exists(expect):
            return Result(False, out, err,
                          f"Inkscape reported success but wrote nothing to "
                          f"{os.path.basename(expect)}. {tail}")
        if os.path.getsize(expect) == 0:
            return Result(False, out, err,
                          f"{os.path.basename(expect)} was written but is EMPTY. {tail}")
        if before is not None and os.path.getmtime(expect) == before:
            return Result(False, out, err,
                          f"{os.path.basename(expect)} was not updated -- this is the "
                          f"stale file from a previous run, not new output. {tail}")

    return Result(True, out, err)


# ─────────────────────────── chain building blocks ───────────────────────────

def select(ids=None, select_all=False):
    """Build a selection action.

    Explicit ids ALWAYS win. `select_all` applies only when no ids were given --
    otherwise passing object_ids alongside it would silently select everything
    instead. That bug shipped once.
    """
    if ids:
        return "select-by-id:" + ",".join(ids)
    return "select-all:all"


def export_tail(out_path, plain_svg=True, extra=None):
    """The trailing actions that write a file. Always ends with export-do."""
    acts = [f"export-filename:{os.path.abspath(out_path)}"]
    if extra:
        acts += list(extra)
    if plain_svg and out_path.lower().endswith(".svg"):
        acts.append("export-plain-svg:true")
    acts.append("export-do")
    return acts
