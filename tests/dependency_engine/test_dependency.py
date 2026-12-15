import unittest
from dependency_engine.dependency import index

def row(name,*deps):
    return {"header":name,"includes":[{"resolution":"unique_suffix","candidates":[d]} for d in deps]}
class IndexTests(unittest.TestCase):
    def test_chain(self):
        r,p=index([row("a.framework/a.h","b.framework/b.h"),row("b.framework/b.h","b.framework/c.h"),row("b.framework/c.h")])
        self.assertEqual(r["unique_edges"],2)
        self.assertEqual(r["cross_framework_edges"],1)
        self.assertEqual(p["rankings"][0]["header"],"b.framework/c.h")
        self.assertEqual(p["rankings"][0]["transitive_dependents"],2)
        self.assertFalse(r["compiler_resolved"])
    def test_cycle_and_duplicate_edges(self):
        r,p=index([row("a","b","b"),row("b","a"),row("c","a"),row("d","d")])
        self.assertEqual(r["unique_edges"],4)
        self.assertEqual(r["cyclic_components"],2)
        self.assertEqual(r["headers_in_cycles"],3)
        self.assertEqual(r["largest_component"],2)
    def test_unresolved_not_edge(self):
        a=row("a")
        a["includes"]=[{"resolution":"ambiguous","candidates":["b","c"]}]
        r,p=index([a,row("b"),row("c")])
        self.assertEqual(r["unique_edges"],0)
        self.assertEqual(r["include_occurrences"]["ambiguous"],1)
    def test_inconsistent_rejected(self):
        with self.assertRaises(ValueError):
            index([row("a","missing")])
        with self.assertRaises(ValueError):
            index([row("a"),row("a")])
if __name__=="__main__":
    unittest.main()
