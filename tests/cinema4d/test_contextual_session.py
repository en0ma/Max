from pathlib import Path
import unittest
from capability_registry.contextual import rows,generated_header
from host.cinema4d.contextual_session import ContextualSession
from host.cinema4d.native_wire import ResourceArgument

class Worker:
    namespace="a"*32
    nonce="b"*32
    sequence=0
    def exchange_contextual(self,ident,receiver,args):
        self.sequence+=1
        self.last=(ident,receiver,args)
        row=next(r for r in rows() if r["id"]==ident)
        return "verified",{"seconds":[0.0],"void":[],"bool":[True],"resource":[ResourceArgument(0x80000001)],"int32":[5159]}[row["result_type"]]

class ContextualTest(unittest.TestCase):
    def test_generated_policy(self):
        path=Path(__file__).resolve().parents[2]/"native/cinema4d/module_template/source/omni_generated_contextual.h"
        self.assertEqual(path.read_text(),generated_header())
    def test_scope_and_checkpoint_gate(self):
        worker=Worker();s=ContextualSession(worker)
        def call(method,receiver,args):
            row=next(r for r in s.rows.values() if "::"+method+"(" in r["signature"])
            return s.invoke(row["id"],{"receiver_id":receiver,"arguments":args})["result"]["value"]
        self.assertIsNone(call("SetTime",worker.namespace+":document",[1]))
        self.assertEqual(worker.last[2],[1.0])
        self.assertFalse(s.discovery_writes_uncheckpointed)
        handle=call("GetCache",worker.namespace+":1",[])
        self.assertEqual(handle,worker.nonce+":r2147483649")
        self.assertEqual(call("GetType",handle,[]),5159)
        with self.assertRaises(ValueError):call("GetType",worker.namespace+":r2147483649",[])
        with self.assertRaises(ValueError):call("ExecutePasses",worker.namespace+":document",[None,True,True,True,1])
        self.assertTrue(call("ExecutePasses",worker.namespace+":document",[None,True,True,True,0]))
        self.assertTrue(s.discovery_writes_uncheckpointed)

    def test_native_factory_argument_scope(self):
        worker=Worker();s=ContextualSession(worker)
        alloc=next(r for r in s.rows.values() if "::Alloc(" in r["signature"])
        insert=next(r for r in s.rows.values() if "::InsertObject(" in r["signature"])
        receiver=worker.namespace+":document"
        owned=s.invoke(alloc["id"],{"receiver_id":receiver,"arguments":[5159]})["result"]["value"]
        args={"receiver_id":receiver,"arguments":[owned,worker.namespace+":root",None,False,True]}
        s.invoke(insert["id"],args)
        self.assertEqual(worker.last[2][:2],[ResourceArgument(0x80000001),ResourceArgument(0x7ffffffe)])
        with self.assertRaises(ValueError):s.prepare(insert["id"],{"receiver_id":receiver,"arguments":[worker.namespace+":1",worker.namespace+":root",None,False,True]})
