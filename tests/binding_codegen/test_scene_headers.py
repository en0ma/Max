import tempfile
import unittest
from pathlib import Path
from binding_codegen.scene_headers import generate_headers,sources

class SceneHeaderBuildTests(unittest.TestCase):
    def test_deterministic_generation_and_drift_gate(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            expected=generate_headers(root)
            self.assertEqual(set(expected),set(sources()))
            self.assertEqual(generate_headers(root,check=True),expected)
            self.assertEqual(generate_headers(root),expected)
            name=next(iter(expected))
            (root/name).write_text("modified",encoding="utf-8")
            with self.assertRaisesRegex(ValueError,"header drift"):
                generate_headers(root,check=True)
            self.assertEqual((root/name).read_text(encoding="utf-8"),"modified")
            generate_headers(root)
            self.assertEqual(generate_headers(root,check=True),expected)
    def test_absent_destination_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):
                generate_headers(Path(d)/"missing")
if __name__=="__main__": unittest.main()
