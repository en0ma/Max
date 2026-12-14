import unittest
from sdk_compiler.msvc_verify import proposals, generate, reusable_flags, classify

class MSVCVerifierTests(unittest.TestCase):
    def test_reviewed_proposal(self):
        records=[{"header":"sdk/frameworks/cinema.framework/foo.h","symbols":[{"kind":"function_declarator","label":"GetPointCount() const"}]}]
        self.assertEqual(proposals(records),[("PointObject","GetPointCount")])
        self.assertIn("static_cast<Signature>",generate("PointObject","GetPointCount"))
        with self.assertRaises(ValueError):
            generate("PointObject","SetPoint")
    def test_flags(self):
        self.assertEqual(reusable_flags(["/Ifoo","/DWIN","/Fofoo.obj","/Fd","old.pdb","/c","/MP2","main.cpp"]),["/Ifoo","/DWIN"])
    def test_diagnostic(self):
        self.assertEqual(classify("fatal error C1083"),"missing_header")
        self.assertEqual(classify("error C2039"),"missing_member")

if __name__=="__main__":
    unittest.main()
