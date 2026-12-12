"""Private stdio transport. Usage: python3 bridge.py client --socket /run/creative/mcp.sock"""
from __future__ import annotations

import argparse
import fcntl
import os
from pathlib import Path
import signal
import socket
import stat
import struct
import subprocess
import sys
import threading
import time

MAX_REQUEST = 4 * 1024 * 1024
MAX_RESPONSE = 32 * 1024 * 1024


def copy_lines(source, target, limit):
    while True:
        line = source.readline(limit + 1)
        if not line:
            return
        if len(line) > limit:
            raise ValueError('MCP frame exceeds its transport limit')
        target.write(line)
        target.flush()


def terminate(process):
    if process.poll() is None:
        os.killpg(process.pid, signal.SIGTERM)
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait(timeout=5)


def owner_matches(connection):
    if hasattr(socket, 'SO_PEERCRED'):
        _, uid, _ = struct.unpack('3i', connection.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
        return uid == os.getuid()
    if hasattr(connection, 'getpeereid'):
        return connection.getpeereid()[0] == os.getuid()
    return True  # The private directory and socket permissions still apply.


def session(connection, command, stopping, *, idle_timeout=900):
    process = None
    source = sink = None
    readers = []
    try:
        if not owner_matches(connection):
            raise PermissionError('MCP peer is not the app user')
        process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                   stderr=None, start_new_session=True)
        source = connection.makefile('rb')
        sink = connection.makefile('wb')
        activity = [time.monotonic()]
        finished = threading.Event()

        def incoming():
            try:
                while True:
                    line = source.readline(MAX_REQUEST + 1)
                    if not line:
                        break
                    if len(line) > MAX_REQUEST:
                        raise ValueError('MCP request exceeds 4 MiB')
                    activity[0] = time.monotonic()
                    process.stdin.write(line)
                    process.stdin.flush()
            except (OSError, ValueError):
                pass
            finally:
                process.stdin.close()

        def outgoing():
            try:
                copy_lines(process.stdout, sink, MAX_RESPONSE)
            except (OSError, ValueError):
                pass
            finally:
                finished.set()

        readers = [threading.Thread(target=incoming, daemon=True),
                   threading.Thread(target=outgoing, daemon=True)]
        for reader in readers:
            reader.start()
        while not stopping.is_set() and not finished.wait(0.2):
            if time.monotonic() - activity[0] > idle_timeout:
                break
    finally:
        if process is not None:
            terminate(process)
        try:
            connection.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        connection.close()
        for reader in readers:
            reader.join(timeout=2)
        for stream in (source, sink, process.stdout if process else None,
                       process.stdin if process else None):
            if stream is not None:
                stream.close()


def serve(path, command, stopping=None):
    stopping = stopping or threading.Event()
    path = Path(path)
    if path.parent.stat().st_uid != os.getuid():
        raise PermissionError('Private IPC directory must belong to the app user')
    os.chmod(path.parent, 0o700)
    with path.with_suffix('.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if path.exists() or path.is_symlink():
            info = path.lstat()
            if not stat.S_ISSOCK(info.st_mode) or info.st_uid != os.getuid():
                raise PermissionError('Refusing to replace a non-owned socket')
            path.unlink()
        with socket.socket(socket.AF_UNIX) as listener:
            listener.bind(str(path))
            os.chmod(path, 0o600)
            listener.listen(2)
            listener.settimeout(0.5)
            capacity = threading.BoundedSemaphore(2)
            threads = []

            def run(connection):
                try:
                    session(connection, command, stopping)
                except Exception as exc:
                    print('MCP session: ' + str(exc), file=sys.stderr, flush=True)
                finally:
                    capacity.release()

            try:
                while not stopping.is_set():
                    try:
                        connection, _ = listener.accept()
                    except socket.timeout:
                        continue
                    if not capacity.acquire(blocking=False):
                        connection.close()
                        continue
                    thread = threading.Thread(target=run, args=(connection,), daemon=True)
                    threads = [item for item in threads if item.is_alive()]
                    threads.append(thread)
                    thread.start()
            finally:
                stopping.set()
                for thread in threads:
                    thread.join(timeout=7)
                path.unlink(missing_ok=True)


def client(path):
    with socket.socket(socket.AF_UNIX) as connection:
        connection.settimeout(20)
        connection.connect(path)
        connection.settimeout(None)
        output = connection.makefile('wb')
        source = connection.makefile('rb')

        def incoming():
            try:
                copy_lines(sys.stdin.buffer, output, MAX_REQUEST)
            except (OSError, ValueError) as exc:
                print(str(exc), file=sys.stderr)
            finally:
                try:
                    connection.shutdown(socket.SHUT_WR)
                except OSError:
                    pass

        thread = threading.Thread(target=incoming, daemon=True)
        thread.start()
        copy_lines(source, sys.stdout.buffer, MAX_RESPONSE)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('client', 'serve'))
    parser.add_argument('--socket', default='/run/creative/mcp.sock')
    parser.add_argument('--app', choices=('blender', 'gimp', 'inkscape'))
    args = parser.parse_args()
    if args.mode == 'client':
        client(args.socket)
    else:
        if not args.app:
            parser.error('--app is required in serve mode')
        stopping = threading.Event()
        for sig in (signal.SIGTERM, signal.SIGINT):
            signal.signal(sig, lambda *_: stopping.set())
        python = '/usr/bin/python3' if args.app == 'inkscape' else '/opt/creative/venv/bin/python'
        serve(args.socket, [python, '/opt/creative/launch.py', args.app], stopping)


if __name__ == '__main__':
    main()
