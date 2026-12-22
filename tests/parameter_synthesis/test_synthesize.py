import unittest
from parameter_synthesis.synthesize import records,generate,schema
from tree_sitter import Language,Parser
import tree_sitter_cpp

class ParameterTests(unittest.TestCase):
    def parse(self,text):
        raw=text.encode()
        return list(records(raw,Parser(Language(tree_sitter_cpp.language())).parse(raw).root_node,"fixture.h"))
    def test_unlisted_class_and_unsigned_argument(self):
        rows=self.parse("struct Extra { UInt64 GetValue(UInt32 i) const; };")
        self.assertEqual(rows[0]["class"],"Extra")
        self.assertEqual(schema(rows[0])["parameters"][0]["wire_element"],"std::uint32_t")
        self.assertIn("cinema::Extra",generate(rows[0]))
        self.assertFalse(schema(rows[0])["runtime_enabled"])
    def test_scalar(self):
        rows=self.parse("struct BaseContainer { Int32 GetValue(Int32 id, Int32 fallback=0) const; };")
        self.assertEqual(rows[0]["args"],["Int32","Int32"])
        self.assertIn("cinema::Int32, cinema::Int32",generate(rows[0]))
        self.assertFalse(schema(rows[0])["runtime_enabled"])
    def test_vector(self):
        rows=self.parse("struct BaseObject { Vector GetTest(const Vector& pos) const; };")
        self.assertEqual(rows[0]["args"],["const Vector&"])
        self.assertIn("const cinema::Vector a0(",generate(rows[0]))
    def test_matrix_argument_and_reference_return(self):
        rows=self.parse("struct BaseObject { const Matrix& GetTest(const Matrix& m) const; };")
        self.assertEqual(rows[0]["args"],["const Matrix&"])
        self.assertEqual(rows[0]["return"],"const Matrix&")
        self.assertIn("const cinema::Matrix a0(",generate(rows[0]))
        self.assertEqual(schema(rows[0])["parameters"][0]["components"],12)
    def test_mutation_candidates_are_compile_only(self):
        from parameter_synthesis.synthesize import select
        rows=self.parse("struct Extra { void SetValue(Int32 i); void SetVector(const Vector& p); void SetStatic(Int32 i) const; static void SetGlobal(Int32 i); void SetPointer(Int32* i); Int32 GetValue(Int32 i) const; };")
        writes=[r for r in rows if r["effect"]=="write"]
        self.assertEqual([r["method"] for r in writes],["SetValue","SetVector"])
        desc=schema(writes[1])
        self.assertEqual(desc["native_signature"],"Extra::SetVector(const Vector&) -> void")
        self.assertFalse(desc["runtime_enabled"])
        self.assertIn("independent_readback",desc["requirements"])
        self.assertIn("void (Obj::*)(const cinema::Vector&)",generate(writes[1]))
        self.assertNotIn("const Obj* self",generate(writes[1]))
        self.assertEqual({r["effect"] for r in select(rows,2)},{"read","write"})
        with self.assertRaises(ValueError): generate({**writes[0],"return":"Int32"})
    def test_reject(self):
        self.assertEqual(self.parse("struct BaseObject { Int32 GetPtr(Int32* x) const; Int32 GetRef(Int32& x) const; Int32 GetMut(Int32 x); static Int32 GetStatic(Int32 x) const; };"),[])
    def test_overload_identity(self):
        rows=self.parse("struct BaseContainer { Int32 GetValue(Int32 id) const; Int32 GetValue(Float id) const; };")
        self.assertEqual(len(rows),2)
        self.assertNotEqual(schema(rows[0])["id"],schema(rows[1])["id"])
    def test_boolean_guard(self):
        row={"class":"BaseObject","method":"GetFoo","return":"Bool","args":["Bool"]}
        self.assertIn("a0 > 1",generate(row))
    def test_scalar_reference_and_six_arguments(self):
        rows=self.parse("struct Extra { const Int32& GetValue(const Int32& a, const bool& b, Float x, Float y, Float z, UInt32 flags) const; };")
        self.assertEqual(len(rows),1)
        row=rows[0]
        self.assertEqual(len(row["args"]),6)
        code=generate(row)
        self.assertIn("const cinema::Int32 a0_native",code)
        self.assertIn("const bool a1_native",code)
        self.assertIn("a1 > 1",code)
        self.assertFalse(schema(row)["runtime_enabled"])
    def test_borrowed_resource_inputs_are_compile_only(self):
        from parameter_synthesis.synthesize import select
        rows=self.parse("struct Extra { Bool HasTarget(const BaseObject* obj) const; Int32 GetValue(Int32 x) const; void SetTarget(const BaseObject* obj); Bool HasMutable(BaseObject* obj) const; Bool HasDouble(const BaseObject** obj) const; Bool HasScalar(const Int32* obj) const; Bool HasQualified(const BaseObject* const obj) const; };")
        self.assertEqual([r["method"] for r in rows],["HasTarget","GetValue"])
        row=rows[0];desc=schema(row)
        self.assertEqual(desc["parameters"][0]["wire_element"],"scoped_resource_id")
        self.assertEqual(desc["parameters"][0]["ownership"],"borrowed_input_hypothesis")
        self.assertFalse(desc["parameters"][0]["native_pointer_on_wire"])
        self.assertFalse(desc["runtime_enabled"])
        self.assertIn("borrowed_lifetime_review",desc["requirements"])
        code=generate(row)
        self.assertIn("const cinema::BaseObject* a0",code)
        self.assertIn("if (!a0) return 0;",code)
        self.assertEqual(select(rows,3)[0]["method"],"HasTarget")
        with self.assertRaises(ValueError):
            schema({**row,"method":"SetTarget","return":"void","effect":"write"})

    def test_reject_injected_type(self):
        with self.assertRaises(ValueError):
            generate({"class":"BaseObject","method":"GetFoo","return":"Bool","args":["Int32*"]})
if __name__=="__main__":
    unittest.main()
