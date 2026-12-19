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

    def test_no_retired_host_launcher_or_strategy(self):
        root=Path(__file__).resolve().parents[2]
        for folder in (root/"scripts",root/".github"/"workflows"):
            for path in folder.rglob("*"):
                if path.suffix not in (".ps1",".yml",".yaml"):continue
                content=path.read_text(encoding="utf-8").lower()
                self.assertNotIn("c4dpy",content,str(path))
        from capability_registry.linker import STRATEGIES
        self.assertNotIn("sdk_python",STRATEGIES)
    def test_no_dynamic_vendor_python_imports(self):
        root=Path(__file__).resolve().parents[2]
        for path in (root/"host").rglob("*.py"):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if not isinstance(node,ast.Call) or not node.args:continue
                func=node.func
                dynamic=(isinstance(func,ast.Name) and func.id=="__import__") or (isinstance(func,ast.Attribute) and func.attr=="import_module")
                arg=node.args[0]
                if dynamic and isinstance(arg,ast.Constant) and isinstance(arg.value,str):
                    self.assertNotIn(arg.value.split(".")[0],("c4d","maxon"),str(path))
