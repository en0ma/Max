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
                    "#define MCOMMAND_SELECTALL 1\n#define ID_MODELING_UNKNOWN_TOOL 2\n// MCOMMAND_FAKE\nstruct BaseObject { Int32 GetCount() const; void Complex(void* p); };")
                z.writestr("nodes.framework/source/fixture.h","namespace maxon { struct Node { Int32 GetCount() const; }; }")
            rows,_=plan(archive);self.assertEqual(len(rows),1)
            digest=hashlib.sha256(archive.read_bytes()).hexdigest()
            row=rows[0]
            receipt={"report":{"evidence":"real_sdk_batch_object_compilation","archive_sha256":digest,
                "selected":1,"counts":{"object_compiled":1},"linked":False,"runtime_enabled":False},
                "results":[{"id":row["id"],"signature":row["signature"],"status":"object_compiled"}]}
            summary,details=report(archive,[receipt])
            parity=summary["modeling_parity"]
            self.assertEqual(parity["observed_candidates"],2)
            self.assertEqual(parity["unbound_candidates"],1)
            self.assertEqual(parity["matched_commands"],0)
            self.assertIn("ID_MODELING_UNKNOWN_TOOL",{row["symbol"] for row in details["modeling_parity"]})
            self.assertEqual(summary["candidate_stages"],{"object_compiled":1})
            self.assertEqual(summary["runtime_verified_signatures"],0)
            self.assertFalse(summary["runtime_coverage_measured"])
            self.assertEqual(details["unverified_methods"][0]["id"],row["id"])
            self.assertEqual(summary["unverified_method_count"],1)
            self.assertTrue(all("parameters" in item for item in details["unmatched_observations"]))
            self.assertEqual(summary["unmatched_syntax_observations"],2)
            self.assertEqual(len(details["unmatched_observations"]),2)
            receipt["results"][0]["status"]="deferred_budget"
            receipt["report"]["counts"]={"deferred_budget":1}
            summary,_=report(archive,[receipt])
            self.assertEqual(summary["candidate_stages"],{"deferred_budget":1})
            receipt["report"]["archive_sha256"]="b"*64
            with self.assertRaises(ValueError):report(archive,[receipt])

    def test_property_candidates_remain_private_and_unverified(self):
        from research_sdk.property_inventory import scan
        import json
        with tempfile.TemporaryDirectory() as tmp:
            archive=Path(tmp)/"sdk.zip"
            with zipfile.ZipFile(archive,"w") as z:
                z.writestr("description/ocamera.res","CONTAINER Ocamera { GROUP OPTICS {\n REAL CAMERA_FOCUS {} /* LONG IGNORE {} */ } }")
                z.writestr("description/olight.res",'CONTAINER Olight { COLOR LIGHT_COLOR {} BUTTON BAKE {} GRADIENT RAMP {} "REAL FAKE {}" }')
                z.writestr("private/description/private.res","CONTAINER Private { REAL SECRET {} }")
                z.writestr("description/other.res","CONTAINER Mismatch { REAL X {} }")
                z.writestr("description/track.h","")
            summary,details=scan(archive)
            self.assertEqual(summary["next_gates"],{"resolve_live_description":2,"review_message_contract":1,"review_value_codec":1})
            self.assertEqual(summary["headers_without_paired_resource"],1)
            self.assertEqual(summary["skipped_resources"],1)
            self.assertNotIn("CAMERA_FOCUS",json.dumps(summary))
            self.assertEqual(details["declarations"][0]["line"],2)
            self.assertTrue(all(not r["runtime_verified"] for r in details["declarations"]))
            self.assertEqual(set(details["candidate_operations"]),{"description_at","parameter_get","parameter_set"})

    def test_receiver_priorities_and_command_reviews(self):
        from host.cinema4d.modeling_parity import COMMAND_GAPS,COMMANDS
        self.assertFalse(COMMAND_GAPS.keys() & COMMANDS.keys())
        with tempfile.TemporaryDirectory() as tmp:
            archive=Path(tmp)/"sdk.zip"
            with zipfile.ZipFile(archive,"w") as z:
                z.writestr("cinema.framework/source/fixture.h",
                    "#define MCOMMAND_BREAKPHONG 9\nstruct OtherObject { Int32 GetSize() const; }; "
                    "struct InstanceObject { Int32 GetSize() const; };")
            summary,details=report(archive)
            self.assertEqual(summary["missing_receiver_families"],1)
            self.assertEqual(details["receiver_priorities"][0]["receiver"],"OtherObject")
            pending=next(r for r in details["modeling_parity"] if r["symbol"]=="MCOMMAND_BREAKPHONG")
            self.assertEqual(pending["gap"],"run licensed comparison")
            self.assertTrue(pending["bound"])
            self.assertEqual(pending["reference_cases"],["break_phong"])
