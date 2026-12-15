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
    def test_semantic_inventory_and_graph(self):
        from capability_registry.sdk_graph import build_sdk_graph
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"sdk.zip"
            with zipfile.ZipFile(p,"w") as z:
                z.writestr("cinema.framework/fixture.h","namespace cinema { struct Base {}; struct Child : public Base { const Matrix& GetMl() const; Child* GetChild() const; static Child* Alloc(); }; using Alias = Child; }")
            report,records=inventory(p)
            graph=build_sdk_graph(records)
            types={t["name"]:t["id"] for t in graph["types"]}
            self.assertIn("cinema::Child",types)
            self.assertIn({"from":types["cinema::Child"],"to":types["cinema::Base"],"kind":"declared_base"},graph["relationships"])
            self.assertIn({"from":types["cinema::Alias"],"to":types["cinema::Child"],"kind":"declared_alias"},graph["relationships"])
            methods={r["name"]:r for r in graph["declarations"]}
            self.assertEqual(methods["GetMl"]["ownership_hint"],"reference_lifetime_unknown")
            self.assertEqual(methods["GetChild"]["ownership_hint"],"pointer_lifetime_unknown")
            self.assertEqual(methods["Alloc"]["ownership_hint"],"allocation_candidate")
            self.assertFalse(graph["runtime_enabled"])
            self.assertGreater(report["counts"]["semantic_method_observations"],0)
    def test_scene_catalog_uses_actual_declaration_labels(self):
        from capability_registry.scene_catalog import contracts, build, lab_catalog
        names=sorted({s for r in contracts() for s in r["native_symbols"]})
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"sdk.zip"
            with zipfile.ZipFile(p,"w") as z:
                z.writestr("cinema.framework/fixture.h","struct Fixture { "+" ".join("void "+n+"();" for n in names)+" };")
            _,records=inventory(p)
            observed={s["label"] for r in records for s in r["symbols"] if s["kind"]=="function_declarator"}
            self.assertEqual(observed,set(names))
            manifest=build(records,"a"*64)
            self.assertEqual(len(lab_catalog(manifest)),len(contracts()))
            records[0]["symbols"]=[s for s in records[0]["symbols"] if s["label"]!="InsertObject"]
            with self.assertRaises(ValueError): lab_catalog(build(records,"a"*64))
if __name__=="__main__":
    unittest.main()
