from pathlib import Path
import tempfile
import unittest
import zipfile
from research_sdk.modeling_descriptions import scan

class ModelingDescriptionTests(unittest.TestCase):
    def test_sdk_resource_types_do_not_admit_unreviewed_commands(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive=Path(tmp)/"sdk.zip"
            with zipfile.ZipFile(archive,"w") as z:
                z.writestr("cinema.framework/source/description/toolextrude.h",
                    "enum { MDATA_EXTRUDE_OFFSET, MDATA_EXTRA }; // MDATA_COMMENT")
                z.writestr("cinema.framework/res/description/toolextrude.res",
                    "CONTAINER toolextrude { REAL MDATA_EXTRUDE_OFFSET { } LONG MDATA_EXTRA { } }")
                z.writestr("cinema.framework/source/private/description/toolprivate.h","enum { MDATA_PRIVATE };")
                z.writestr("cinema.framework/source/description/toolunknown.h","enum { MDATA_UNKNOWN };")
            summary,rows=scan(archive)
            by_symbol={r["symbol"]:r for r in rows}
            self.assertEqual(set(by_symbol),{"MDATA_EXTRUDE_OFFSET","MDATA_EXTRA","MDATA_UNKNOWN"})
            self.assertEqual(by_symbol["MDATA_EXTRUDE_OFFSET"]["resource_type"],"REAL")
            self.assertEqual(by_symbol["MDATA_EXTRA"]["resource_type"],"LONG")
            self.assertIsNone(by_symbol["MDATA_UNKNOWN"]["resource_type"])
            self.assertEqual(by_symbol["MDATA_EXTRA"]["reviewed_policy_references"],[])
            self.assertIn("ID_MODELING_EXTRUDE_TOOL",by_symbol["MDATA_EXTRUDE_OFFSET"]["reviewed_policy_references"])
            self.assertEqual(summary["with_resource_type"],2)
            self.assertFalse(any(r["runtime_verified"] for r in rows))
