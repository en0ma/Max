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
