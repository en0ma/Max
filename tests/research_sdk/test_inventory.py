import tempfile
from pathlib import Path
import unittest
import zipfile
from research_sdk.inventory import inventory

class TestInventory(unittest.TestCase):
    def test_archive(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"sdk.zip"
            with zipfile.ZipFile(p,"w") as z:
                z.writestr("core.framework/a.h",'#include "b.h"\nstruct A { int get() const; };')
                z.writestr("core.framework/b.h","enum E { X };")
                z.writestr("outside.h","using I = int;")
            report,records=inventory(p)
            self.assertEqual(report["counts"]["headers"],3)
            self.assertEqual(report["counts"]["struct_specifier"],1)
            self.assertEqual(report["counts"]["function_declarator"],1)
            self.assertEqual(report["counts"]["includes_unique_suffix"],1)
            self.assertEqual(report["frameworks"]["(outside frameworks)"]["headers"],1)
            self.assertFalse(report["compiler_verified"])
            self.assertEqual(len(records),3)
if __name__=="__main__":
    unittest.main()
