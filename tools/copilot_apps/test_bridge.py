"""Regression checks. Usage: python -m unittest discover -s tools/copilot_apps -p test_*.py"""
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from bridge import Bridge, serve
from native import artifacts, atomic_json, bounded_run, confined, make_job, sha256
from configure import merge


class Checks(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def test_protocol_error_then_recovery(self):
        requests = [b'[]\n', b'{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-11-25"}}\n',
                    b'{"jsonrpc":"2.0","id":2,"method":"tools/list"}\n',
                    b'{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"blender_run_script","arguments":{}}}\n']
        output = io.BytesIO()
        serve(Bridge(self.root, 'blender'), io.BytesIO(b''.join(requests)), output)
        results = [json.loads(line) for line in output.getvalue().splitlines()]
        self.assertIn('error', results[0])
        self.assertEqual(results[1]['result']['protocolVersion'], '2025-11-25')
        self.assertEqual(len(results[2]['result']['tools']), 4)
        self.assertTrue(results[3]['result']['isError'])

    def test_traversal_and_symlink_rejected(self):
        with self.assertRaises(ValueError):
            confined(self.root, '../outside.py', exists=False)
        target = self.root.parent / (self.root.name + '-external')
        target.write_text('outside')
        self.addCleanup(target.unlink)
        link = self.root / 'linked.py'
        try:
            link.symlink_to(target)
        except OSError:
            self.skipTest('Host does not allow creation of test symlinks')
        with self.assertRaises(ValueError):
            confined(self.root, 'linked.py')

    def test_staging_and_changed_preview(self):
        recipe = self.root / 'test.py'
        recipe.write_text('print(1)')
        source = self.root / 'original.blend'
        source.write_bytes(b'untouched input')
        job = make_job(self.root, 'blender', 'test.py', 'original.blend')
        (job / 'input.blend').write_bytes(b'changed staged copy')
        self.assertEqual(source.read_bytes(), b'untouched input')
        png = job / 'output' / 'preview.png'
        png.write_bytes(b'\x89PNG\r\n\x1a\n' + b'\x00' * 8 + b'\x00\x00\x00\x01' * 2)
        receipt = {'app': 'blender', 'state': 'complete', 'artifacts': artifacts(job)}
        atomic_json(job / 'status.json', receipt)
        self.assertEqual(Bridge(self.root, 'blender').call('blender_preview', {'job_id': job.name})[0]['type'], 'image')
        png.write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'changed'):
            Bridge(self.root, 'blender').call('blender_preview', {'job_id': job.name})
        with self.assertRaisesRegex(ValueError, 'another'):
            Bridge(self.root, 'gimp').call('gimp_job_status', {'job_id': job.name})

    def test_bounded_native_process_is_terminated(self):
        log = self.root / 'timeout.log'
        with self.assertRaises(TimeoutError):
            bounded_run([sys.executable, '-c', 'import time; time.sleep(30)'], cwd=self.root,
                        env=dict(os.environ), log=log, timeout=0.15)

    def test_merge_preserves_other_servers_and_idempotence(self):
        path = self.root / 'mcp.json'
        path.write_text(json.dumps({'servers': {'other': {'command': 'existing'}}, 'inputs': [{'id': 'keep'}]}))
        merge(path, 'servers', 'creative', {'command': 'python'})
        first = sha256(path)
        merge(path, 'servers', 'creative', {'command': 'python'})
        self.assertEqual(sha256(path), first)
        data = json.loads(path.read_text())
        self.assertEqual(data['servers']['other']['command'], 'existing')
        self.assertEqual(data['inputs'], [{'id': 'keep'}])
        self.assertEqual(len(list(self.root.glob('*.bak'))), 1)


if __name__ == '__main__':
    unittest.main()
