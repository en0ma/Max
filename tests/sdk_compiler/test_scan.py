import unittest
from sdk_compiler.scan import methods, eligible, wrapper, objects

class CompilerTests(unittest.TestCase):
    def test_stream(self):
        self.assertEqual(list(objects('{"a":1}\n{"b":2}')), [{"a":1},{"b":2}])
    def test_access_and_generation(self):
        record={"tagUsed":"class","inner":[{"kind":"CXXMethodDecl","name":"Private","type":{"qualType":"Int32 () const"}},{"kind":"AccessSpecDecl","access":"public"},{"kind":"CXXMethodDecl","name":"GetPointCount","type":{"qualType":"Int32 () const"}}]}
        a,b=list(methods(record))
        self.assertEqual(a["access"],"private")
        self.assertEqual(eligible("PointObject",b,{"GetPointCount":1}),("int","candidate"))
        self.assertIn("self->GetPointCount()",wrapper("PointObject","GetPointCount","int"))
    def test_resolved_compiler_evidence(self):
        from capability_registry.compiler_graph import compiler_graph,canonical
        from capability_registry.registry import key_for
        record={"tagUsed":"struct","inner":[{"kind":"CXXMethodDecl","name":"GetRelPos",
                 "type":{"qualType":"Vector () const","desugaredQualType":"maxon::Vector () const"}}]}
        row={**next(methods(record)),"class":"BaseObject"}
        sig="BaseObject::GetRelPos() const -> Vector"
        self.assertEqual(canonical(row),sig)
        data={"evidence":"clang_preprocessed_ast","runtime_enabled":False,
              "types":[{"name":"cinema::BaseObject","bases":[]}],"methods":[row]}
        graph=compiler_graph(data,{key_for(sig):{}})
        self.assertTrue(any(e["kind"]=="compiler_signature_match" and e["to"]==key_for(sig) for e in graph["relationships"]))
        self.assertFalse(graph["runtime_enabled"])
        self.assertEqual(graph["methods"][0]["desugared_signature"],"maxon::Vector () const")
        self.assertEqual(compiler_graph(None,{})["status"],"unavailable")
        with self.assertRaises(ValueError): compiler_graph({**data,"runtime_enabled":True},{})
        self.assertIsNone(canonical({**row,"static":True}))

    def test_reject_overload(self):
        row={"name":"GetPointCount","kind":"CXXMethodDecl","access":"public","static":False,"deleted":False,"variadic":False,"params":[],"signature":"Int32 () const"}
        self.assertEqual(eligible("PointObject",row,{"GetPointCount":2})[0],None)
        row["signature"]="Int32 *() const"
        self.assertEqual(eligible("PointObject",row,{"GetPointCount":1})[0],None)

if __name__=="__main__":
    unittest.main()
