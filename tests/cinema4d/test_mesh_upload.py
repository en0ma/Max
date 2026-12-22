import unittest
from threading import RLock

from capability_registry.scene_catalog import SCENE_LIMIT
from host.cinema4d.external_session import ExternalSession
from host.cinema4d.native_jobs import LocalTools
from host.cinema4d.native_mcp import Session
from host.cinema4d.native_wire import ResourceArgument, encode_request
from host.cinema4d.scene_mcp import BatchItem, register


class UploadWorker:
    namespace="a"*32
    def __init__(self,sequence=0):
        self.sequence=sequence
        self.frames=[]
        self.lock=RLock()

    def exchange_contextual(self,ident,receiver,args):
        self.sequence+=1
        encode_request(self.sequence,ident,receiver,args)
        self.frames.append(args)
        p,f,xyz,ids,po,fo=args
        if po+len(xyz.values)//3<p or fo+len(ids.values)//4<f:
            return "verified",[self.sequence]
        return "verified",[ResourceArgument(0x40000001) if receiver==0x7fffffff else True]

    def execute(self,*args):
        raise AssertionError("unexpected managed route")


def setup(sequence=0):
    worker=UploadWorker(sequence)
    session=Session(worker,None,("a"*64,"2027100","b"*64))
    session.discovery=ExternalSession(worker)
    tools=LocalTools()
    register(tools,session,None,namespace=worker.namespace,start_sequence=sequence,
             enabled_opcodes=[],discovery=session.discovery)
    ids={r["method"]:k for k,r in session.discovery.rows.items()}
    return worker,tools.functions,ids


def arguments(points,faces,receiver="e1"):
    return {"receiver_id":UploadWorker.namespace+":"+receiver,
            "arguments":[points,faces,list(range(points*3)),[0,1,points-1,points-1]*faces]}


class UploadTests(unittest.TestCase):
    def test_uncertain_page_reports_context_and_never_replays(self):
        worker,_,ids=setup()
        calls=[]
        def fail(ident,receiver,args):
            worker.sequence+=1;calls.append(args)
            if len(calls)==2:raise RuntimeError('native typed call rejected: 4')
            return 'verified',[worker.sequence]
        worker.exchange_contextual=fail
        with self.assertRaises(RuntimeError) as stopped:
            ExternalSession(worker).invoke(ids['alloc_polygon'],arguments(2052,684,'document'))
        self.assertEqual(stopped.exception.native_transfer,{'method':'alloc_polygon','page':2,'pages':2,'sequence':2})
        self.assertEqual(len(calls),2)

    def test_full_mesh_attribution_and_batch_sequence(self):
        worker,tools,ids=setup()
        a=arguments(3000,1100)
        b=arguments(4,2050,"document")
        result=tools["invoke_batch"]([BatchItem(capability_id=ids[method],arguments=args)
            for method,args in (("resize_polygon",a),("alloc_polygon",b))]).structuredContent
        self.assertTrue(result["completed"])
        self.assertEqual(result["outcomes"][1]["result"]["value"],worker.namespace+":d1073741825")
        self.assertEqual([frame[4:] for frame in worker.frames],[[0,0],[1365,1024],[2730,1100],[0,0],[4,1024],[4,2048]])
        for frames,args in ((worker.frames[:3],a),(worker.frames[3:],b)):
            for i in (2,3):
                self.assertEqual([v for frame in frames for v in frame[i].values],args["arguments"][i])

    def test_preflight_rejects_late_bad_face_and_exhausted_batch(self):
        worker,tools,ids=setup(SCENE_LIMIT-5)
        a=arguments(3000,1200)
        item=BatchItem(capability_id=ids["resize_polygon"],arguments=a)
        with self.assertRaises(ValueError):tools["invoke_batch"]([item,item])
        a["arguments"][3][-1]=3000
        with self.assertRaises(ValueError):tools["invoke_capability"](item.capability_id,a)
        self.assertEqual(worker.frames,[])

    def test_rejects_unacknowledged_frame(self):
        worker,_,ids=setup()
        def bad(*args):
            worker.sequence+=1
            return "verified",[True]
        worker.exchange_contextual=bad
        with self.assertRaisesRegex(RuntimeError,"acknowledgement"):
            ExternalSession(worker).invoke(ids["resize_polygon"],arguments(1366,1))
        self.assertEqual(worker.sequence,1)
