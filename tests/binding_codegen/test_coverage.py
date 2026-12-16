import hashlib
from pathlib import Path
import tempfile
import unittest
import zipfile
from binding_codegen.coverage import report
from binding_codegen.native_batch import plan

class CoverageTests(unittest.TestCase):
    def test_evidence_and_unmatched_signatures_are_separate(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive=Path(tmp)/"sdk.zip"
            with zipfile.ZipFile(archive,"w") as z:
                z.writestr("cinema.framework/source/fixture.h",
                    "struct BaseObject { Int32 GetCount() const; void Complex(void* p); };")
                z.writestr("nodes.framework/source/fixture.h","namespace maxon { struct Node { Int32 GetCount() const; }; }")
            rows,_=plan(archive);self.assertEqual(len(rows),1)
            digest=hashlib.sha256(archive.read_bytes()).hexdigest()
            row=rows[0]
            receipt={"report":{"evidence":"real_sdk_batch_object_compilation","archive_sha256":digest,
                "selected":1,"counts":{"object_compiled":1},"linked":False,"runtime_enabled":False},
                "results":[{"id":row["id"],"signature":row["signature"],"status":"object_compiled"}]}
            summary,details=report(archive,[receipt])
            self.assertEqual(summary["candidate_stages"],{"object_compiled":1})
            self.assertEqual(summary["runtime_verified_signatures"],0)
            self.assertFalse(summary["runtime_coverage_measured"])
            self.assertEqual(summary["unmatched_syntax_observations"],2)
            self.assertEqual(len(details["unmatched_observations"]),2)
            receipt["report"]["archive_sha256"]="b"*64
            with self.assertRaises(ValueError):report(archive,[receipt])
