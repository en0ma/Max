import json
from pathlib import Path
import tempfile
import unittest
from capability_registry.registry import build

CONTRACTS=[("BaseObject","GetRelPos","Vector","vec3",())]
SYM="omni_BaseObject_GetRelPos"
ROW={"class":"BaseObject","method":"GetRelPos","return":"Vector"}
class RegistryTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.root=Path(self.temp.name)
    def tearDown(self):
        self.temp.cleanup()
    def put(self,name,value):
        p=self.root/name
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_text(json.dumps(value),encoding="utf-8")
    def typed(self):
        self.put("typed-report/typed-details.private.json",[{"symbol":SYM,"status":"compiled"}])
        self.put("typed-report/expected-exports.private.json",[SYM])
    def link(self,n=1):
        self.put("typed-link-report.json",{"evidence":"real_sdk_plugin_link_and_export_check",
            "link_verified":True,"expected_exports":n,"verified_exports":n,"sha256":"a"*64})
    def test_missing(self):
        _,s=build(self.root,CONTRACTS)
        self.assertEqual(s["unique_signature_candidates"],0)
        self.assertEqual(s["sources_present"],0)
    def test_merge_and_link(self):
        self.typed(); self.link()
        self.put("automatic-report/automatic-candidates.private.json",
                 {"discovered":[ROW],"trials":[{**ROW,"status":"compiled"}]})
        r,s=build(self.root,CONTRACTS)
        self.assertEqual(s["unique_signature_candidates"],1)
        self.assertEqual(s["best_evidence_counts"],{"linked_export":1})
        self.assertFalse(r["capabilities"][0]["runtime_enabled"])
        self.assertEqual(s["runtime_verified"],0)
    def test_bad_count(self):
        self.typed(); self.link(2)
        _,s=build(self.root,CONTRACTS)
        self.assertFalse(s["link_evidence_complete"])
        self.assertEqual(s["best_evidence_counts"],{"object_compiled":1})
    def test_wrong_exports(self):
        self.typed(); self.link()
        self.put("typed-report/expected-exports.private.json",["wrong"])
        _,s=build(self.root,CONTRACTS)
        self.assertFalse(s["link_evidence_complete"])
    def test_rejected_candidate(self):
        self.put("typed-report/typed-details.private.json",[{"symbol":SYM,"status":"signature_mismatch"}])
        _,s=build(self.root,CONTRACTS)
        self.assertEqual(s["best_evidence_counts"],{"discovered":1})
    def test_deterministic(self):
        self.typed()
        r,s=build(self.root,CONTRACTS)
        self.assertEqual((r,s),build(self.root,CONTRACTS))
    def test_unknown_symbol(self):
        self.put("typed-report/typed-details.private.json",[{"symbol":"unreviewed","status":"compiled"}])
        with self.assertRaises(ValueError): build(self.root,CONTRACTS)
if __name__=="__main__":
    unittest.main()
