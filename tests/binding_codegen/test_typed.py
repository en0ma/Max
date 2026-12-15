import unittest
from pathlib import Path
from binding_codegen.typed import CONTRACTS, generate, proposed, scene_header

class TypedTests(unittest.TestCase):
    def test_generated_scene_header_matches_compiler(self):
        header=Path(__file__).resolve().parents[2]/"native/cinema4d/module_template/source/omni_generated_scene_bindings.h"
        self.assertEqual(header.read_text(encoding="utf-8"),scene_header())
    def test_vec3(self):
        c=next(c for c in CONTRACTS if c[1]=="GetRelPos")
        symbol,code=generate(c)
        self.assertEqual(symbol,"omni_BaseObject_GetRelPos")
        self.assertIn("capacity < 3",code)
        self.assertIn("out[2]",code)
    def test_matrix(self):
        c=next(c for c in CONTRACTS if c[1]=="GetMg")
        _,code=generate(c)
        self.assertIn("capacity < 12",code)
        self.assertIn("value.sqmat.v3.z",code)
    def test_args(self):
        c=next(c for c in CONTRACTS if c[1]=="GetInt32")
        _,code=generate(c)
        self.assertIn("cinema::Int32, cinema::Int32",code)
        self.assertIn("a1",code)
    def test_reject(self):
        with self.assertRaises(ValueError):
            generate(("BaseObject","SetMg","void","f64",()))
    def test_proposal(self):
        rows=[{"header":"cinema.framework/a.h","symbols":[{"kind":"function_declarator","label":"GetMg() const"}]}]
        self.assertEqual([c[1] for c in proposed(rows)],["GetMg"])
if __name__=="__main__":
    unittest.main()
