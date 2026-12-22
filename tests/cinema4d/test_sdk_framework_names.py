import unittest
from pathlib import Path

class FrameworkNames(unittest.TestCase):
    def test_graph_dependency_uses_public_sdk_framework_name(self):
        root=Path(__file__).resolve().parents[2]
        cmake=(root/"native/cinema4d/module_template/project/CMakeLists.txt").read_text()
        script=(root/"scripts/build-and-test-cinema4d.ps1").read_text()
        for name in ("graph.framework","nodes.framework","asset.framework"):
            self.assertIn(name,cmake)
            self.assertIn(name,script)
        self.assertNotIn("assets.framework",cmake)
        self.assertIn("sdk-frameworks.json",script)
