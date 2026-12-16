import unittest
from host.cinema4d.graph_plan import compile_plan
from host.cinema4d.external_editor import Rejected

class GraphPlanTests(unittest.TestCase):
    def test_composed_topology_and_unreviewed_edges(self):
        rule={"dynamic_nodes":{
            "a":{"id":"a","path":"a","asset":"asset.a","ports":{"a/out":"output"},"removable":True},
            "b":{"id":"b","path":"b","asset":"asset.b","ports":{"b/in":"input"},"removable":False},
            "c":{"id":"c","path":"c","asset":"asset.c","ports":{"c/out":"output"},"removable":True}},
            "dynamic_edges":[["a/out","b/in"],["c/out","b/in"]]}
        initial={"nodes":[["b","asset.b"]],"edges":[]}
        steps=[{"op":"add","node":"a"},{"op":"connect","source":"a/out","target":"b/in"}]
        first=compile_plan(rule,initial,steps)
        self.assertEqual(first["after"],{"nodes":[["a","asset.a"],["b","asset.b"]],"edges":[["a/out","b/in"]]})
        second=compile_plan(rule,first["after"],[{"op":"add","node":"c"},
            {"op":"replace_input","source":"c/out","target":"b/in"},{"op":"remove","node":"a"}])
        self.assertEqual(second["after"],{"nodes":[["b","asset.b"],["c","asset.c"]],"edges":[["c/out","b/in"]]})
        for bad in ([{"op":"add","node":"unknown"}],[{"op":"remove","node":"a"}],
                    [{"op":"remove","node":"b"}],[{"op":"connect","source":"b/in","target":"a/out"}]):
            with self.assertRaises(Rejected):compile_plan(rule,first["after"],bad)
        foreign={"nodes":[["b","asset.b"],["c","asset.c"]],"edges":[["unreviewed/out","b/in"]]}
        with self.assertRaises(Rejected):compile_plan(rule,foreign,[{"op":"replace_input","source":"c/out","target":"b/in"}])

    def test_disconnect_requires_exact_reviewed_single_input(self):
        rule={"dynamic_nodes":{
            "a":{"id":"a","path":"a","asset":"asset.a","ports":{"a/out":"output"},"removable":True},
            "b":{"id":"b","path":"b","asset":"asset.b","ports":{"b/in":"input"},"removable":False}},
            "dynamic_edges":[["a/out","b/in"]]}
        before={"nodes":[["a","asset.a"],["b","asset.b"]],"edges":[["a/out","b/in"]]}
        step={"op":"disconnect","source":"a/out","target":"b/in"}
        result=compile_plan(rule,before,[step,{"op":"remove","node":"a"}])
        self.assertEqual(result["after"],{"nodes":[["b","asset.b"]],"edges":[]})
        self.assertEqual(before["edges"],[["a/out","b/in"]])
        for edges in ([],[["a/out","b/in"],["foreign/out","b/in"]]):
            with self.assertRaises(Rejected):compile_plan(rule,{**before,"edges":edges},[step])
        with self.assertRaises(Rejected):compile_plan(rule,before,[{**step,"source":"foreign/out"}])
        with self.assertRaises(Rejected):compile_plan(rule,before,[step,step])
