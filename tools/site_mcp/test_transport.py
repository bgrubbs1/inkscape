"""Transport regression. Usage: python3 -m unittest discover -s tools/site_mcp"""
import json
import os
from pathlib import Path
import socket
import stat
import sys
import tempfile
import threading
import time
import unittest

from bridge import serve


class Transport(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='mcp-', dir='/tmp')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.path = self.root / 'mcp.sock'
        self.stop = threading.Event()
        self.fake = self.root / 'fake.py'
        self.fake.write_text('import sys,json,os\n'
                             'for line in sys.stdin:\n'
                             ' d=json.loads(line); print(json.dumps({"id":d["id"],"result":d["params"],"pid":os.getpid()}),flush=True)\n')
        self.server = threading.Thread(target=serve, args=(self.path, [sys.executable, str(self.fake)], self.stop))
        self.server.start()
        self.addCleanup(self.shutdown)
        deadline = time.monotonic() + 5
        while not self.path.exists() and time.monotonic() < deadline:
            time.sleep(0.01)
        self.assertTrue(self.path.exists())

    def shutdown(self):
        self.stop.set()
        self.server.join(timeout=10)
        self.assertFalse(self.server.is_alive())

    def test_chunked_and_large_frames(self):
        data = {'jsonrpc': '2.0', 'id': 8, 'params': {'image': 'A' * (2 * 1024 * 1024)}}
        line = (json.dumps(data) + '\n').encode()
        with socket.socket(socket.AF_UNIX) as connection:
            connection.settimeout(10)
            connection.connect(str(self.path))
            for offset in range(0, len(line), 8191):
                connection.sendall(line[offset:offset + 8191])
            response = json.loads(connection.makefile('rb').readline())
            self.assertEqual(response['result'], data['params'])
            child = response['pid']
        deadline = time.monotonic() + 7
        while time.monotonic() < deadline:
            try:
                os.kill(child, 0)
            except ProcessLookupError:
                break
            time.sleep(0.05)
        else:
            self.fail('Disconnected session left its owned child alive')

    def test_private_permissions(self):
        self.assertEqual(stat.S_IMODE(self.path.stat().st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(self.root.stat().st_mode), 0o700)

    def test_half_close_preserves_last_response(self):
        with socket.socket(socket.AF_UNIX) as connection:
            connection.settimeout(8)
            connection.connect(str(self.path))
            connection.sendall(b'{"id":5,"params":"last request"}\n')
            connection.shutdown(socket.SHUT_WR)
            with connection.makefile('rb') as response:
                self.assertEqual(json.loads(response.readline())['result'], 'last request')

    def test_second_server_cannot_replace_listener(self):
        with self.assertRaises(BlockingIOError):
            serve(self.path, [sys.executable, str(self.fake)], threading.Event())
        with socket.socket(socket.AF_UNIX) as connection:
            connection.settimeout(5)
            connection.connect(str(self.path))
            connection.sendall(b'{"id":1,"params":"original listener"}\n')
            self.assertEqual(json.loads(connection.makefile('rb').readline())['result'], 'original listener')


if __name__ == '__main__':
    unittest.main()
