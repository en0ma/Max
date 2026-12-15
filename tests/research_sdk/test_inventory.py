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
                z.writestr("cinema.framework/fixture.h","namespace cinema { struct Base {}; struct Child : public Base { const Matrix& GetMl() const; Child* GetChild() const; static Child* Alloc(); Child GetValue(const Base& v) const; }; using Alias = Child; }")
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
            self.assertIn({"from":methods["GetValue"]["id"],"to":types["cinema::Base"],"kind":"parameter_type"},graph["relationships"])
            self.assertIn({"from":methods["GetValue"]["id"],"to":types["cinema::Child"],"kind":"returns"},graph["relationships"])
            self.assertEqual(methods["GetMl"]["canonical_hypothesis"],"Child::GetMl() const -> const Matrix&")
            from capability_registry.genome import build_genome
            from capability_registry.scene_catalog import contracts
            from capability_registry.registry import key_for
            sig=methods["GetMl"]["canonical_hypothesis"]
            genome=build_genome({"capabilities":[{"id":key_for(sig),"signature":sig,"runtime_enabled":False}]},contracts(),records)
            self.assertIn({"from":methods["GetMl"]["id"],"to":key_for(sig),"kind":"lexical_signature_match"},genome["relationships"])
            self.assertFalse(graph["runtime_enabled"])
            self.assertGreater(report["counts"]["semantic_method_observations"],0)
    def test_scene_catalog_uses_actual_declaration_labels(self):
        from capability_registry.scene_catalog import contracts, build, lab_catalog
        names=sorted({s for r in contracts() for s in r["native_symbols"]})
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"sdk.zip"
            with zipfile.ZipFile(p,"w") as z:
                reflection={"IsPure","GetMembers","Invoke"}
                z.writestr("cinema.framework/fixture.h","struct Fixture { "+" ".join("void "+n+"();" for n in names if n not in reflection)+" };")
                z.writestr("core.framework/source/maxon/reflectionbase.h","struct Reflection { "+" ".join("void "+n+"();" for n in sorted(reflection))+" };")
            _,records=inventory(p)
            observed={s["label"] for r in records for s in r["symbols"] if s["kind"]=="function_declarator"}
            self.assertEqual(observed,set(names))
            manifest=build(records,"a"*64)
            self.assertEqual(len(lab_catalog(manifest)),len(contracts()))
            import json
            self.assertEqual(lab_catalog(json.loads(json.dumps(manifest))),lab_catalog(manifest))
            for record in records:
                record["symbols"]=[s for s in record["symbols"] if s["label"]!="InsertObject"]
            with self.assertRaises(ValueError): lab_catalog(build(records,"a"*64))
if __name__=="__main__":
    unittest.main()
