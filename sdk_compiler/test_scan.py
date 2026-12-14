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
    def test_reject_overload(self):
        row={"name":"GetPointCount","kind":"CXXMethodDecl","access":"public","static":False,"deleted":False,"variadic":False,"params":[],"signature":"Int32 () const"}
        self.assertEqual(eligible("PointObject",row,{"GetPointCount":2})[0],None)
        row["signature"]="Int32 *() const"
        self.assertEqual(eligible("PointObject",row,{"GetPointCount":1})[0],None)

if __name__=="__main__":
    unittest.main()
