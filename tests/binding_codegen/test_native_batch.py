import tempfile
import unittest
import zipfile
from pathlib import Path
from binding_codegen.native_batch import plan,render_batch,compile_plan

class NativeBatchTests(unittest.TestCase):
    def test_batch_and_bisection(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"sdk.zip"
            with zipfile.ZipFile(path,"w") as z:
                z.writestr("cinema.framework/source/fixture.h",
                    "struct Extra { Int32 GetCount() const; Float GetValue(Int32 index) const; void SetValue(Float v); Vector GetVector() const; };")
            rows,_=plan(path)
            self.assertEqual(len(rows),4)
            self.assertEqual(rows,plan(path)[0])
            code=render_batch(rows)
            self.assertEqual(code.count('#include "c4d.h"'),1)
            self.assertEqual(code.count('extern "C" int ob_batch_'),4)
            bad=next(r for r in rows if "::SetValue(" in r["signature"])
            marker="ob_batch_"+bad["id"].split(":")[1]
            def compiler(code,attempt):return marker not in code,"signature_mismatch"
            results,attempts=compile_plan(rows,compiler,batch_size=4)
            self.assertGreater(attempts,1)
            self.assertEqual(sum(r["status"]=="object_compiled" for r in results),3)
            self.assertEqual(next(r for r in results if r["id"]==bad["id"])["status"],"signature_mismatch")
            results,attempts=compile_plan(rows,compiler,batch_size=4,max_attempts=1)
            self.assertEqual(attempts,1)
            self.assertTrue(all(r["status"]=="deferred_budget" for r in results))
            with self.assertRaises(ValueError):render_batch([rows[0],rows[0]])
            with self.assertRaises(ValueError):render_batch([{**rows[0],"signature":"wrong"}])

    def test_evidence_joins_exact_archive_without_admission(self):
        from capability_registry.binding_discovery import candidates,merge,merge_batch_evidence
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"sdk.zip"
            with zipfile.ZipFile(path,"w") as z:
                z.writestr("cinema.framework/source/fixture.h","struct Extra { Int32 GetCount() const; };")
            registry={"sdk_archive_sha256":"a"*64,"capabilities":[]}
            merge(registry,candidates(path)[0])
            results,_=compile_plan(plan(path)[0],lambda code,attempt:(True,"ok"))
            report={"evidence":"real_sdk_batch_object_compilation","archive_sha256":"a"*64,
                "selected":1,"counts":{"object_compiled":1},"linked":False,"runtime_enabled":False}
            merge_batch_evidence(registry,{"report":report,"results":results})
            self.assertEqual(registry["capabilities"][0]["best_evidence"],"object_compiled")
            self.assertFalse(registry["capabilities"][0]["runtime_enabled"])
            with self.assertRaises(ValueError):merge_batch_evidence(registry,{"report":{**report,"archive_sha256":"b"*64},"results":results})

    def test_discovery_link_staging_and_independent_exports(self):
        import hashlib
        from binding_codegen.native_link import stage,inspect_exports
        from capability_registry.binding_discovery import candidates,merge,merge_batch_evidence,merge_link_evidence
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);archive=root/"sdk.zip"
            with zipfile.ZipFile(archive,"w") as z:
                z.writestr("cinema.framework/source/fixture.h","struct Extra { Int32 GetCount() const; };")
            sha=hashlib.sha256(archive.read_bytes()).hexdigest()
            results,_=compile_plan(plan(archive)[0],lambda code,attempt:(True,"ok"))
            report={"evidence":"real_sdk_batch_object_compilation","archive_sha256":sha,
                "selected":1,"counts":{"object_compiled":1},"linked":False,"runtime_enabled":False}
            evidence={"report":report,"results":results}
            source=root/"main.cpp";source.write_text("// disposable",encoding="utf-8")
            staged=stage(archive,evidence,source)
            symbol=staged["exports"][0]["symbol"]
            self.assertIn('__declspec(dllexport) int '+symbol,(root/"omni_discovery_link_probe.h").read_text())
            with self.assertRaises(ValueError):stage(archive,evidence,source)
            linked=inspect_exports(staged,"  1 0 00001000 "+symbol+"\n","b"*64)
            missing=inspect_exports(staged,"","b"*64)
            self.assertEqual(missing["report"]["verified"],0)
            registry={"sdk_archive_sha256":sha,"capabilities":[]};merge(registry,candidates(archive)[0])
            with self.assertRaises(ValueError):merge_link_evidence(registry,linked)
            merge_batch_evidence(registry,evidence)
            merge_link_evidence(registry,linked)
            self.assertEqual(registry["capabilities"][0]["best_evidence"],"linked_export")
            self.assertFalse(registry["capabilities"][0]["runtime_enabled"])

    def test_discovery_dispatch_generated_without_method_handlers(self):
        from binding_codegen.discovery_dispatch import generate
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"sdk.zip"
            with zipfile.ZipFile(path,"w") as z:
                z.writestr("cinema.framework/source/fixture.h",
                    "struct BaseObject { Vector GetPosition() const; Int32 GetValue(Int32 i) const; Bool IsReady() const; void SetValue(Float v); };")
            rows,_=plan(path)
            code,supported=generate(rows)
            self.assertEqual(len(supported),2)
            self.assertEqual({r["components"] for r in supported},{1,3})
            for row in supported:
                self.assertIn('{"'+row["id"]+'", &omni::native_call::Binding<',code)
                self.assertIn(row["symbol"]+"::"+row["symbol"],code)
            self.assertEqual(code,generate(list(reversed(rows)))[0])
            self.assertNotIn("SetValue",code)
            self.assertNotIn("IsReady",code)
            with self.assertRaises(ValueError):generate([rows[0],rows[0]])
            self.assertEqual(generate([])[1],[])
