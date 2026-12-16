import unittest
from pathlib import Path
from host.cinema4d.external_session import ExternalSession
from host.cinema4d.native_wire import IndexBufferArgument,RealBufferArgument,encode_request
from capability_registry.modeling_commands import generated_header,request

class Worker:
    namespace="a"*32
    sequence=0
    def exchange_contextual(self,ident,receiver,args):
        encode_request(self.sequence+1,ident,receiver,args)
        self.sequence+=1
        self.last=(receiver,args)
        return "verified",[True]

class ModelingTests(unittest.TestCase):
    def test_generated_policy(self):
        path=Path(__file__).resolve().parents[2]/"native/cinema4d/module_template/source/omni_generated_modeling.h"
        self.assertEqual(path.read_text(),generated_header())
    def test_generic_native_modeling_call(self):
        w=Worker();s=ExternalSession(w)
        ident=next(r["id"] for r in s.rows.values() if r["method"]=="modeling_command")
        args={"receiver_id":w.namespace+":e1","arguments":["MCOMMAND_TRIANGULATE","polygon",[1,2],{}]}
        self.assertTrue(s.invoke(ident,args)["result"]["value"])
        self.assertEqual(w.last,(1,["MCOMMAND_TRIANGULATE",1,IndexBufferArgument((1,2)),RealBufferArgument(())]))
        for values in (["MCOMMAND_TRIANGULATE","all",[1],{}],["MCOMMAND_TRIANGULATE","polygon",[1,1],{}],
                       ["MCOMMAND_TRIANGULATE","polygon",[True],{}],["UNKNOWN","all",[],{}],
                       ["MCOMMAND_TRIANGULATE","polygon",[],{}],["MCOMMAND_TRIANGULATE","all",[],{"x":1}]):
            with self.assertRaises(ValueError):s.prepare(ident,{**args,"arguments":values})
        s.evaluated=True
        with self.assertRaises(ValueError):s.prepare(ident,args)
    def test_settings_are_exact_and_bounded(self):
        options={"MDATA_SUBDIVIDE_SUB":1,"MDATA_SUBDIVIDE_SIMPLESUB":1,"MDATA_SUBDIVIDE_HYPER":False}
        self.assertEqual(request("MCOMMAND_SUBDIVIDE","all",[],options),[1.,1.,0.])
        for invalid in ({"MDATA_SUBDIVIDE_SUB":2},{"MDATA_SUBDIVIDE_HYPER":1},{"MDATA_SUBDIVIDE_SIMPLESUB":True}):
            with self.assertRaises(ValueError):request("MCOMMAND_SUBDIVIDE","all",[],{**options,**invalid})

    def test_extrude_uses_same_canonical_route(self):
        from capability_registry.modeling_commands import COMMANDS
        w=Worker();s=ExternalSession(w)
        ident=next(r["id"] for r in s.rows.values() if r["method"]=="modeling_command")
        settings={name:bool(lo) if kind=="bool" else lo for name,kind,lo,hi in COMMANDS["ID_MODELING_EXTRUDE_TOOL"]["settings"]}
        args={"receiver_id":w.namespace+":e1","arguments":["ID_MODELING_EXTRUDE_TOOL","polygon",[0],settings]}
        self.assertTrue(s.invoke(ident,args)["result"]["value"])
        self.assertEqual(w.last[1][0],"ID_MODELING_EXTRUDE_TOOL")
        settings["MDATA_EXTRUDE_CREATENGONS"]=True
        with self.assertRaises(ValueError):s.prepare(ident,args)

    def test_point_edge_and_polygon_selection_inversion(self):
        class SelectionWorker(Worker):
            def exchange_contextual(self,ident,receiver,args):
                super().exchange_contextual(ident,receiver,args)
                return "verified",[IndexBufferArgument((2,3))]
        w=SelectionWorker();s=ExternalSession(w)
        ident=next(r["id"] for r in s.rows.values() if r["method"]=="modeling_command")
        for mode,wire in (("polygon",1),("point",2),("edge",3)):
            args={"receiver_id":w.namespace+":e1","arguments":["MCOMMAND_SELECTINVERSE",mode,[0,1],{}]}
            self.assertEqual(s.invoke(ident,args)["result"]["value"],[2,3])
            self.assertEqual(w.last[1][1],wire)
        self.assertEqual(request("MCOMMAND_SELECTINVERSE","edge",[],{}),[])
        with self.assertRaises(ValueError):request("MCOMMAND_DELETE","edge",[0],{})
        with self.assertRaises(ValueError):request("MCOMMAND_DELETE","point",[],{})
        with self.assertRaises(ValueError):request("MCOMMAND_SELECTINVERSE",[],[],{})
