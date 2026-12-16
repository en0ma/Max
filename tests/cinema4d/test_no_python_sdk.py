"""The native runtime must not import the Cinema 4D Python SDK."""
import ast
from pathlib import Path
import unittest

class NativeOnlyTests(unittest.TestCase):
    def test_host_has_no_sdk_imports(self):
        root=Path(__file__).resolve().parents[2]
        for path in (root/"host"/"cinema4d").glob("*.py"):
            tree=ast.parse(path.read_text(encoding="utf-8"),filename=str(path))
            for node in ast.walk(tree):
                if isinstance(node,ast.Import):
                    for alias in node.names:
                        self.assertNotIn(alias.name.split(".")[0],("c4d","maxon"),str(path))
                elif isinstance(node,ast.ImportFrom):
                    self.assertNotIn((node.module or "").split(".")[0],("c4d","maxon"),str(path))
