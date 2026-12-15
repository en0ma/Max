import unittest
from auto_discovery.synthesize import class_records, generate, select
from tree_sitter import Parser, Language
import tree_sitter_cpp

class SynthesisTests(unittest.TestCase):
    def parse(self, text):
        raw=text.encode()
        return list(class_records(raw,Parser(Language(tree_sitter_cpp.language())).parse(raw).root_node,"fixture.h"))
    def test_scoped_public_const(self):
        rows=self.parse("class BaseObject { Int32 GetPrivate() const; public: Vector GetNewValue() const; Int32 GetArg(int x) const; static Int32 GetStatic() const; Int32 GetMutable(); Int32* GetPtr() const; };")
        self.assertEqual([r["method"] for r in rows],["GetNewValue"])
        self.assertIn("capacity < 3",generate(rows[0]))
    def test_const_reference_copy(self):
        rows=self.parse("struct BaseObject { const Matrix& GetLocal() const; Matrix& GetMutable() const; const Vector&& GetMove() const; };")
        self.assertEqual([r["return"] for r in rows],["const Matrix&"])
        self.assertIn("using Ret = const cinema::Matrix&",generate(rows[0]))
        self.assertIn("Ret value = ",generate(rows[0]))
    def test_sdk_class_expansion(self):
        rows=self.parse("struct Other { UInt64 GetCount() const; struct Nested { Int32 GetN() const; }; }; namespace other { struct Foreign { Int32 GetX() const; }; }")
        self.assertEqual([(r["class"],r["return"]) for r in rows],[("Other","UInt64")])
        self.assertIn("cinema::Other",generate(rows[0]))
        self.assertEqual(select(rows,5),rows)
        with self.assertRaises(ValueError): generate({"class":"Bad;","method":"GetX","return":"Int32"})
    def test_conditional_access(self):
        rows=self.parse("class BaseObject { public:\n#if FOO\nprivate:\n#endif\nInt32 GetHidden() const;\npublic: Int32 GetPublic() const; };")
        self.assertEqual([r["method"] for r in rows],["GetPublic"])
    def test_round_robin(self):
        rows=[{"class":"BaseTime","method":"GetA"},{"class":"BaseTime","method":"GetB"},{"class":"BaseObject","method":"GetC"}]
        self.assertEqual([r["method"] for r in select(rows,2)],["GetA","GetC"])
    def test_injection(self):
        with self.assertRaises(ValueError):
            generate({"class":"BaseObject","method":"GetX;bad","return":"Int32"})
if __name__=="__main__":
    unittest.main()
