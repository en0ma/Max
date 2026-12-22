from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from host.cinema4d.acceptance_diagnostics import native_stage
from host.cinema4d.native_mcp import NativeProcess
from host.cinema4d.native_wire import encode_request


class DiagnosticTests(unittest.TestCase):
    def test_receipt_requires_exact_session_sequence_and_known_phase(self):
        nonce = 'a' * 32
        raw = f'OBD1 {nonce} 2 mesh_detached_tags'.encode()
        self.assertEqual(native_stage(raw, nonce, 2), 'mesh_detached_tags')
        self.assertEqual(native_stage(raw.replace(b'mesh_detached_tags', b'weight_set_map'), nonce, 2), 'weight_set_map')
        for invalid in (raw + b'\n', raw.replace(b' 2 ', b' 3 '),
                        raw.replace(b'a', b'b', 1), raw.replace(b'mesh_detached_tags', b'private detail'),
                        b'x' * 161):
            self.assertIsNone(native_stage(invalid, nonce, 2))

    def test_failed_call_attaches_correlated_label_without_replaying_request(self):
        ident = 'ob:' + 'b' * 32
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp) / ('omni-' + 'a' * 32)
            directory.mkdir()
            worker = NativeProcess(directory, object(), external=True)
            raw = encode_request(1, ident, 0x7fffffff, [])
            response = b'OR03' + raw[4:28] + bytes((4, 0, 0, 0))
            (directory / '1.diagnostic').write_bytes(
                f'OBD1 {worker.nonce} 1 mesh_detached_tags'.encode())
            with patch.object(worker, 'wait', return_value=response) as wait:
                with self.assertRaises(RuntimeError) as caught:
                    worker.exchange_contextual(ident, 0x7fffffff, [])
            self.assertEqual(caught.exception.native_stage, 'mesh_detached_tags')
            self.assertEqual(worker.sequence, 1)
            self.assertTrue(worker.failed)
            self.assertEqual(len(list(directory.glob('*.request'))), 1)
            wait.assert_called_once()
