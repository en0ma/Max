import tempfile
from pathlib import Path
import unittest
import zipfile
from research_sdk.command_inventory import scan

class CommandInventoryTests(unittest.TestCase):
    def test_observation_is_not_authority(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive=Path(tmp)/"sdk.zip"
            with zipfile.ZipFile(archive,"w") as z:
                z.writestr("cinema.framework/source/commands.h",
                    '#define MCOMMAND_TEST 7\n// MSG_FAKE\nconst char* s="IDM_FAKE";\nenum X {\n MDATA_TEST=8,\n};\nvoid f(){g(MSG_REAL);g(MCOMMAND_TEST);}\n')
            summary,rows=scan(archive)
            self.assertEqual(summary["unique_identifiers"],3)
            self.assertEqual(summary["definition_candidates"],2)
            by_symbol={r["symbol"]:r for r in rows}
            self.assertEqual(len(by_symbol["MCOMMAND_TEST"]["locations"]),2)
            self.assertFalse(any(r["runtime_enabled"] for r in rows))
            self.assertEqual(by_symbol["MSG_REAL"]["locations"][0]["kind"],"reference")
