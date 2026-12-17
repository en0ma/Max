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
        self.assertEqual(request("MCOMMAND_SUBDIVIDE","all",[],options),[1.,1.,0.,0.])
        for invalid in ({"MDATA_SUBDIVIDE_SUB":6},{"MDATA_SUBDIVIDE_HYPER":1},{"MDATA_SUBDIVIDE_SIMPLESUB":True}):
            with self.assertRaises(ValueError):request("MCOMMAND_SUBDIVIDE","all",[],{**options,**invalid})

    def test_knife_vector_settings_use_existing_native_route(self):
        w=Worker();s=ExternalSession(w)
        ident=next(r["id"] for r in s.rows.values() if r["method"]=="modeling_command")
        settings={"MDATA_KNIFE_P1":[0,1,2],"MDATA_KNIFE_V1":[0,0,1],
                  "MDATA_KNIFE_P2":[3,4,5],"MDATA_KNIFE_V2":[0,0,1],"MDATA_KNIFE_ANGLE":0.0}
        args={"receiver_id":w.namespace+":e1","arguments":["MCOMMAND_KNIFE","all",[],settings]}
        self.assertTrue(s.invoke(ident,args)["result"]["value"])
        self.assertEqual(w.last[1],["MCOMMAND_KNIFE",0,IndexBufferArgument(()),
                         RealBufferArgument((0.,1.,2.,0.,0.,1.,3.,4.,5.,0.,0.,1.,0.))])
        for bad in ([1,2],[True,2,3],[1,float("inf"),3],"1,2,3"):
            with self.assertRaises(ValueError):
                request("MCOMMAND_KNIFE","all",[],{**settings,"MDATA_KNIFE_P1":bad})

    def test_extrude_uses_same_canonical_route(self):
        from capability_registry.modeling_commands import COMMANDS
        w=Worker();s=ExternalSession(w)
        ident=next(r["id"] for r in s.rows.values() if r["method"]=="modeling_command")
        settings={name:bool(lo) if kind=="bool" else lo for name,kind,lo,hi in COMMANDS["ID_MODELING_EXTRUDE_TOOL"]["settings"]}
        args={"receiver_id":w.namespace+":e1","arguments":["ID_MODELING_EXTRUDE_TOOL","polygon",[0],settings]}
        self.assertTrue(s.invoke(ident,args)["result"]["value"])
        self.assertEqual(w.last[1][0],"ID_MODELING_EXTRUDE_TOOL")
        settings["MDATA_EXTRUDE_CREATENGONS"]=True
        self.assertTrue(s.invoke(ident,args)["result"]["value"])
        args["arguments"][1]="ngon"
        self.assertTrue(s.invoke(ident,args)["result"]["value"])
        self.assertEqual(w.last[1][1],4)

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

    def test_native_mesh_bulk_factory_and_resize(self):
        from host.cinema4d.native_wire import ResourceArgument
        class MeshWorker(Worker):
            def exchange_contextual(self,ident,receiver,args):
                super().exchange_contextual(ident,receiver,args)
                return "verified",[ResourceArgument(0x40000001) if receiver==0x7fffffff else True]
        w=MeshWorker();s=ExternalSession(w)
        ids={r["method"]:r["id"] for r in s.rows.values()}
        values=[4,1,[0,0,0,100,0,0,100,100,0,0,100,0],[0,1,2,3]]
        args={"receiver_id":w.namespace+":document","arguments":values}
        self.assertEqual(s.invoke(ids["alloc_polygon"],args)["result"]["value"],w.namespace+":d1073741825")
        args["receiver_id"]=w.namespace+":e1"
        self.assertTrue(s.invoke(ids["resize_polygon"],args)["result"]["value"])
        self.assertEqual(w.last[1][2],RealBufferArgument(tuple(float(v) for v in values[2])))
        for bad in ([4,1,values[2],[0,1,2,4]],[4,1,values[2],[0,1,2,0]],[4,1,values[2][:-1],values[3]],[True,1,values[2],values[3]]):
            with self.assertRaises(ValueError):s.prepare(ids["resize_polygon"],{**args,"arguments":bad})

    def test_make_editable_returns_existing_detached_lease(self):
        from host.cinema4d.native_wire import ResourceArgument
        class ConvertWorker(Worker):
            def exchange_contextual(self,ident,receiver,args):
                super().exchange_contextual(ident,receiver,args)
                return "verified",[ResourceArgument(0x40000001)]
        w=ConvertWorker();s=ExternalSession(w)
        ident=next(r["id"] for r in s.rows.values() if r["method"]=="modeling_command")
        args={"receiver_id":w.namespace+":e1","arguments":["MCOMMAND_MAKEEDITABLE","all",[],{}]}
        self.assertEqual(s.invoke(ident,args)["result"]["value"],w.namespace+":d1073741825")
        with self.assertRaises(ValueError):s.prepare(ident,{**args,"arguments":["MCOMMAND_MAKEEDITABLE","polygon",[1],{}]})

    def test_counted_native_mesh_readback_slices(self):
        class Reader(Worker):
            def exchange_contextual(self,ident,receiver,args):
                super().exchange_contextual(ident,receiver,args)
                return "verified",[IndexBufferArgument((0,1,2,2)) if args==[0,1] else RealBufferArgument((1.,2.,3.,4.,5.,6.))]
        w=Reader();s=ExternalSession(w)
        ids={r["method"]:r["id"] for r in s.rows.values()}
        args={"receiver_id":w.namespace+":e1","arguments":[0,2]}
        self.assertEqual(s.invoke(ids["mesh_point_slice"],args)["result"]["value"],[1.,2.,3.,4.,5.,6.])
        self.assertEqual(s.invoke(ids["mesh_face_slice"],{**args,"arguments":[0,1]})["result"]["value"],[0,1,2,2])
        for offset in (65535,65536,2147483645):
            self.assertEqual(s.invoke(ids["mesh_point_slice"],{**args,"arguments":[offset,2]})["result"]["value"],[1.,2.,3.,4.,5.,6.])
        for bad in ([-1,1],[0,0],[0,1366],[2147483646,2],[2147483648,1],[False,1]):
            with self.assertRaises(ValueError):s.prepare(ids["mesh_point_slice"],{**args,"arguments":bad})
        with self.assertRaises(RuntimeError):s.invoke(ids["mesh_group_slice"],{**args,"arguments":[0,1]})

    def test_chunked_point_write_projection(self):
        w=Worker();s=ExternalSession(w)
        ident=next(r["id"] for r in s.rows.values() if r["method"]=="mesh_point_write")
        args={"receiver_id":w.namespace+":e1","arguments":[2000,[1,2,3,4,5,6]]}
        self.assertTrue(s.invoke(ident,args)["result"]["value"])
        self.assertEqual(w.last[1],[2000,RealBufferArgument((1.,2.,3.,4.,5.,6.))])
        for offset in (65535,65536,2147483645):
            self.assertTrue(s.invoke(ident,{**args,"arguments":[offset,[1,2,3,4,5,6]]})["result"]["value"])
        for bad in ([0,[]],[0,[1,2]],[0,[True,2,3]],[2147483646,[1,2,3,4,5,6]],[0,[float("nan"),2,3]],[0,[1]*4098]):
            with self.assertRaises(ValueError):s.prepare(ident,{**args,"arguments":bad})

    def test_native_bevel_weld_and_edge_cut_policies(self):
        from capability_registry.modeling_commands import COMMANDS,ENUM_VALUES
        w=Worker();s=ExternalSession(w)
        ident=next(r["id"] for r in s.rows.values() if r["method"]=="modeling_command")
        for name,mode,selection in (("ID_XBEVELTOOL","edge",[0]),("ID_MODELING_WELD_TOOL","point",[0,1]),("ID_MODELING_EDGECUT_TOOL","edge",[0])):
            options={key:[] if kind=="profile" else ENUM_VALUES[key][0] if kind=="enum" else bool(lo) if kind=="bool" else lo
                     for key,kind,lo,hi in COMMANDS[name]["settings"]}
            args={"receiver_id":w.namespace+":e1","arguments":[name,mode,selection,options]}
            self.assertTrue(s.invoke(ident,args)["result"]["value"])
            self.assertEqual(w.last[1][0],name)
        bevel={key:[] if kind=="profile" else ENUM_VALUES[key][0] if kind=="enum" else bool(lo) if kind=="bool" else lo
               for key,kind,lo,hi in COMMANDS["ID_XBEVELTOOL"]["settings"]}
        for invalid in (1,"private.mode",True):
            with self.assertRaises(ValueError):request("ID_XBEVELTOOL","edge",[0],{**bevel,"MDATA_BEVEL_MASTER_MODE":invalid})
        with self.assertRaises(ValueError):request("ID_MODELING_WELD_TOOL","point",[0],{"MDATA_WELD_TOPOINT":False,"MDATA_WELD_VISIBLE":False})

    def test_current_state_to_object_uses_same_detached_result_projection(self):
        from host.cinema4d.native_wire import ResourceArgument
        class ConvertWorker(Worker):
            def exchange_contextual(self,ident,receiver,args):
                super().exchange_contextual(ident,receiver,args)
                return "verified",[ResourceArgument(0x40000001)]
        w=ConvertWorker();s=ExternalSession(w)
        ident=next(r["id"] for r in s.rows.values() if r["method"]=="modeling_command")
        settings={"MDATA_CURRENTSTATETOOBJECT_INHERITANCE":False,"MDATA_CURRENTSTATETOOBJECT_KEEPANIMATION":False,
                  "MDATA_CURRENTSTATETOOBJECT_NOGENERATE":False,"MDATA_CURRENTSTATETOOBJECT_LOD":1}
        args={"receiver_id":w.namespace+":e1","arguments":["MCOMMAND_CURRENTSTATETOOBJECT","all",[],settings]}
        self.assertEqual(s.invoke(ident,args)["result"]["value"],w.namespace+":d1073741825")
        self.assertEqual(w.last[1][-1],RealBufferArgument((0.,0.,0.,1.)))
        with self.assertRaises(ValueError):request("MCOMMAND_CURRENTSTATETOOBJECT","all",[],{**settings,"MDATA_CURRENTSTATETOOBJECT_KEEPANIMATION":True})

    def test_join_uses_native_parent_operand_and_detached_result(self):
        from host.cinema4d.native_wire import ResourceArgument
        class JoinWorker(Worker):
            def exchange_contextual(self,ident,receiver,args):
                super().exchange_contextual(ident,receiver,args)
                return "verified",[ResourceArgument(0x40000001)]
        w=JoinWorker();s=ExternalSession(w)
        ident=next(r["id"] for r in s.rows.values() if r["method"]=="modeling_command")
        args={"receiver_id":w.namespace+":e1","arguments":["MCOMMAND_JOIN","all",[],{"MDATA_JOIN_MERGE_SELTAGS":False}]}
        self.assertEqual(s.invoke(ident,args)["result"]["value"],w.namespace+":d1073741825")
        self.assertEqual(w.last[1][-1],RealBufferArgument((0.,)))
        with self.assertRaises(ValueError):request("MCOMMAND_JOIN","all",[],{"MDATA_JOIN_MERGE_SELTAGS":True})

    def test_live_modeling_description_is_bounded_public_metadata(self):
        class DescriptionWorker(Worker):
            data=(1,1,0,1,-1,2,0,-1,-1)
            def exchange_contextual(self,ident,receiver,args):
                super().exchange_contextual(ident,receiver,args)
                return "verified",[IndexBufferArgument(self.data)]
        w=DescriptionWorker();s=ExternalSession(w)
        ident=next(r["id"] for r in s.rows.values() if r["method"]=="modeling_description")
        args={"receiver_id":w.namespace+":document","arguments":["ID_MODELING_WELD_TOOL"]}
        value=s.invoke(ident,args)["result"]["value"]
        self.assertTrue(value["registered_description_loaded"])
        self.assertEqual(value["settings"][0],{"symbol":"MDATA_WELD_TOPOINT","type_status":"matches","hidden":False,"editable":True,"choices_match":None})
        self.assertEqual(value["settings"][1]["type_status"],"mismatch")
        self.assertEqual(value["description_source"],"registered_resource")
        w.data=(2,*w.data[1:])
        self.assertEqual(s.invoke(ident,args)["result"]["value"]["description_source"],"tool_plugin")
        w.data=(0,)
        self.assertEqual(s.invoke(ident,args)["result"]["value"],{"registered_description_loaded":False,"settings":[]})
        w.data=(1,0,0,-1,-1,1,0,0,-1)
        with self.assertRaises(RuntimeError):s.invoke(ident,args)
        with self.assertRaises(ValueError):s.prepare(ident,{**args,"arguments":["private.unreviewed"]})

    def test_native_split_keeps_source_and_returns_detached_resource(self):
        from host.cinema4d.native_wire import ResourceArgument
        class SplitWorker(Worker):
            def exchange_contextual(self,ident,receiver,args):
                super().exchange_contextual(ident,receiver,args)
                return "verified",[ResourceArgument(0x40000001)]
        w=SplitWorker();s=ExternalSession(w)
        ident=next(r["id"] for r in s.rows.values() if r["method"]=="modeling_command")
        args={"receiver_id":w.namespace+":e1","arguments":["MCOMMAND_SPLIT","polygon",[1,3],{"MDATA_SPLIT_KEEPPOLYGONS":True}]}
        self.assertEqual(s.invoke(ident,args)["result"]["value"],w.namespace+":d1073741825")
        self.assertEqual(w.last[1][2:], [IndexBufferArgument((1,3)),RealBufferArgument((1.,))])
        for mode,indices,keep in (("all",[],True),("polygon",[],True),("polygon",[1],False)):
            with self.assertRaises(ValueError):request("MCOMMAND_SPLIT",mode,indices,{"MDATA_SPLIT_KEEPPOLYGONS":keep})

    def test_result_observation_walks_all_native_polygon_leaves(self):
        from host.cinema4d.native_modeling_acceptance import observe_result
        kinds={"root":5140,"a":5100,"b":5100}
        children={"root":"a","a":None,"b":None}
        siblings={"a":"b","b":None}
        def call(method,receiver,*args):
            data={"get_type":kinds.get(receiver),"get_name":receiver,"get_pos":[0.,0.,0.],
                  "get_rot":[0.,0.,0.],"get_scale":[1.,1.,1.],"down":children.get(receiver),
                  "next_object":siblings.get(receiver),"mesh_point_count":3,"mesh_face_count":1,
                  "mesh_point_slice":[0.,0.,0.,1.,0.,0.,0.,1.,0.],"mesh_face_slice":[0,1,2,2],
                  "mesh_group_slice":[0]}
            return {"value":data[method]}
        rows=observe_result(call,"root")
        self.assertEqual([r["parent"] for r in rows],[None,0,0])
        self.assertEqual(rows[2]["polygons"],[0,1,2,2])
        siblings["b"]="a"
        with self.assertRaises(RuntimeError):observe_result(call,"root")

    def test_bend_verifier_rejects_unchanged_or_reordered_source_geometry(self):
        from host.cinema4d.native_modeling_acceptance import verify_bend_geometry
        points=[-20.,-50.,0.,20.,-50.,0.,-20.,0.,0.,20.,0.,0.,-20.,50.,0.,20.,50.,0.]
        source={"points":points}
        row={"type":5100,"position":[0.,0.,0.],"rotation":[0.,0.,0.],"scale":[1.,1.,1.],
             "points":points[:],"polygons":[0,1,3,3,0,3,2,2,2,3,5,5,2,5,4,4]}
        with self.assertRaises(RuntimeError):verify_bend_geometry(source,[row])
        row["points"]=[v for i in reversed(range(0,18,3)) for v in points[i:i+3]]
        with self.assertRaises(RuntimeError):verify_bend_geometry(source,[row])
        row["points"][0]+=3.
        verify_bend_geometry(source,[row])
        row["position"]=[1.,0.,0.]
        with self.assertRaises(RuntimeError):verify_bend_geometry(source,[row])

    def test_result_observation_rejects_invalid_slice_and_aggregate_budget(self):
        from host.cinema4d.native_modeling_acceptance import observe_result
        counts=(3,1)
        coords=[0.,0.,0.,1.,0.,0.,0.,1.,0.]
        faces=[0,1,2,2]
        groups=[0]
        def call(method,receiver,*args):
            data={"get_type":5100,"get_name":"mesh","get_pos":[0.,0.,0.],
                  "get_rot":[0.,0.,0.],"get_scale":[1.,1.,1.],"down":None,
                  "mesh_point_count":counts[0],"mesh_face_count":counts[1],
                  "mesh_point_slice":coords,"mesh_face_slice":faces,"mesh_group_slice":groups}
            return {"value":data[method]}
        self.assertEqual(observe_result(call,"mesh")[0]["points"],coords)
        coords.pop()
        with self.assertRaises(RuntimeError):observe_result(call,"mesh")
        coords.append(0.)
        faces[0]=3
        with self.assertRaises(RuntimeError):observe_result(call,"mesh")
        faces[0]=0
        groups[0]=1
        with self.assertRaises(RuntimeError):observe_result(call,"mesh")
        groups[0]=0
        counts=(250000,250000)
        with self.assertRaisesRegex(RuntimeError,"geometry budget"):observe_result(call,"mesh")

    def test_selected_triangulation_acceptance_rejects_count_only_success(self):
        from host.cinema4d.native_modeling_acceptance import verify_selected_triangulation
        points=[0.,0.,0.,100.,0.,0.,200.,0.,0.,0.,100.,0.,100.,100.,0.,200.,100.,0.]
        row={"type":5100,"points":points,"polygons":[0,1,4,4,0,4,3,3,1,2,5,4]}
        verify_selected_triangulation([row],points)
        row["polygons"]=[0,1,3,3,1,4,3,3,2,5,4,1]
        verify_selected_triangulation([row],points)
        row["polygons"]=[0,1,3,3,1,4,3,3,1,4,5,2]
        with self.assertRaises(RuntimeError):verify_selected_triangulation([row],points)
        row["polygons"]=[0,1,4,4,0,4,3,3,1,2,5,3]
        with self.assertRaises(RuntimeError):verify_selected_triangulation([row],points)

    def test_native_ngon_creation_and_group_selection_use_same_route(self):
        from capability_registry.modeling_commands import request
        options={"MDATA_UNTRIANGULATE_ANGLE":True,"MDATA_UNTRIANGULATE_NGONS":True,
                 "MDATA_UNTRIANGULATE_ANGLE_RAD":0.001}
        self.assertEqual(request("MCOMMAND_UNTRIANGULATE","all",[],options),[1.,1.,0.001])
        for mode,indices,settings in (("polygon",[0],options),("all",[],{**options,"MDATA_UNTRIANGULATE_NGONS":False}),
                                      ("all",[],{**options,"MDATA_UNTRIANGULATE_ANGLE_RAD":3.2})):
            with self.assertRaises(ValueError):request("MCOMMAND_UNTRIANGULATE",mode,indices,settings)
        class GroupWorker(Worker):
            def exchange_contextual(self,ident,receiver,args):
                super().exchange_contextual(ident,receiver,args)
                return "verified",[IndexBufferArgument((1,))]
        w=GroupWorker();s=ExternalSession(w)
        ident=next(r["id"] for r in s.rows.values() if r["method"]=="modeling_command")
        args={"receiver_id":w.namespace+":e1","arguments":["MCOMMAND_SELECTINVERSE","ngon",[0],{}]}
        self.assertEqual(s.invoke(ident,args)["result"]["value"],[1])
        self.assertEqual(w.last[1],[ "MCOMMAND_SELECTINVERSE",4,IndexBufferArgument((0,)),RealBufferArgument(())])
        with self.assertRaises(ValueError):request("MCOMMAND_DELETE","ngon",[0],{})

    def test_bridge_uses_ordered_native_face_operands(self):
        w=Worker();s=ExternalSession(w)
        ident=next(r["id"] for r in s.rows.values() if r["method"]=="modeling_command")
        settings={"MDATA_BRIDGE_SUBDIVISION":0,"MDATA_BRIDGE_KEEP_POLYGONS":True,
                  "MDATA_BRIDGE_RESTRICT":False,"MDATA_BRIDGE_USE_SMART_BRIDGE":False,
                  "MDATA_BRIDGE_REVERSE":False,"MDATA_BRIDGE_SPIN_STEPS":0}
        args={"receiver_id":w.namespace+":e1","arguments":["ID_MODELING_BRIDGE_TOOL","polygon",[3,1],settings]}
        self.assertTrue(s.invoke(ident,args)["result"]["value"])
        self.assertEqual(w.last[1],["ID_MODELING_BRIDGE_TOOL",1,IndexBufferArgument((3,1)),RealBufferArgument((0.,1.,0.,0.,0.,0.))])
        for selection in ([0],[1,1],[0,1,2]):
            with self.assertRaises(ValueError):request("ID_MODELING_BRIDGE_TOOL","polygon",selection,settings)
        with self.assertRaises(ValueError):request("ID_MODELING_BRIDGE_TOOL","polygon",[0,1],{**settings,"MDATA_BRIDGE_KEEP_POLYGONS":False})

    def test_loop_and_ring_project_native_seed_and_return_selection(self):
        from host.cinema4d.native_wire import IndexBufferArgument
        class SelectionWorker(Worker):
            def exchange_contextual(self,ident,receiver,args):
                super().exchange_contextual(ident,receiver,args)
                return "verified",[IndexBufferArgument((2,6,10))]
        w=SelectionWorker();s=ExternalSession(w)
        ident=next(r["id"] for r in s.rows.values() if r["method"]=="modeling_command")
        for name in ("LOOP","RING"):
            cmd="ID_MODELING_"+name+"_TOOL"
            settings={"MDATA_"+name+"_SEL_STOP_AT_"+suffix:True for suffix in ("SELECTIONS","NON_QUADS","POLES")}
            args={"receiver_id":w.namespace+":e1","arguments":[cmd,"edge",[2],settings]}
            self.assertEqual(s.invoke(ident,args)["result"]["value"],[2,6,10])
            self.assertEqual(w.last[1],[cmd,3,IndexBufferArgument((2,)),RealBufferArgument((1.,1.,1.))])
            for mode,seed in (("polygon",[2]),("edge",[]),("edge",[2,6])):
                with self.assertRaises(ValueError):request(cmd,mode,seed,settings)

    def test_native_growth_accepts_ngon_groups_and_creation_options(self):
        from capability_registry.modeling_commands import COMMANDS,ENUM_VALUES
        for cmd in ("MCOMMAND_SUBDIVIDE","ID_MODELING_EXTRUDE_TOOL","ID_MODELING_EXTRUDE_INNER_TOOL"):
            settings={name:ENUM_VALUES[name][0] if kind=="enum" else bool(hi) if kind=="bool" else lo for name,kind,lo,hi in COMMANDS[cmd]["settings"]}
            self.assertEqual(len(request(cmd,"ngon",[3,6],settings)),len(settings))
            with self.assertRaises(ValueError):request(cmd,"ngon",[],settings)
        for cmd,name in (("ID_XBEVELTOOL","MDATA_BEVEL_CORNER_NGON"),("ID_MODELING_EDGECUT_TOOL","MDATA_EDGECUT_CREATENGONS")):
            settings={key:[] if kind=="profile" else ENUM_VALUES[key][0] if kind=="enum" else bool(lo) if kind=="bool" else lo
                      for key,kind,lo,hi in COMMANDS[cmd]["settings"]}
            settings[name]=True
            self.assertEqual(len(request(cmd,"edge",[0],settings)),len(settings))

    def test_full_width_component_indices_and_current_selection(self):
        w=Worker();s=ExternalSession(w)
        ids={r["method"]:r["id"] for r in s.rows.values()}
        def invoke(cmd,mode,indices,settings):
            args={"receiver_id":w.namespace+":e1","arguments":[cmd,mode,indices,settings]}
            return s.invoke(ids["modeling_command"],args)["result"]["value"]
        self.assertTrue(invoke("MCOMMAND_TRIANGULATE","polygon",[65536,2147483647],{}))
        self.assertEqual(w.last[1][2],IndexBufferArgument((65536,2147483647)))
        for invalid in ([-1],[2**31],[False],"all",None,[1]*4097,list(range(4097))):
            with self.assertRaises(ValueError):invoke("MCOMMAND_TRIANGULATE","polygon",invalid,{})
        for cmd,setting,value in (("MCOMMAND_DISCONNECT","MDATA_DISCONNECT_PRESERVEGROUPS",True),
                                  ("MCOMMAND_REVERSENORMALS","MDATA_REVERSENORMALS_USERNORMALS",False)):
            self.assertTrue(invoke(cmd,"polygon","current",{setting:value}))
            self.assertEqual(w.last[1],[cmd,1,None,RealBufferArgument((float(value),))])
            for bad in ({},{setting:int(value)},{setting:1.5}):
                with self.assertRaises(ValueError):invoke(cmd,"polygon",[0],bad)
            with self.assertRaises(ValueError):invoke(cmd,"point",[0],{setting:value})
        self.assertTrue(invoke("MCOMMAND_REVERSENORMALS","polygon",[0],{"MDATA_REVERSENORMALS_USERNORMALS":True}))
        with self.assertRaises(ValueError):invoke("MCOMMAND_TRIANGULATE","all","current",{})
        for cmd,mode in (("ID_MODELING_LOOP_TOOL","edge"),("ID_MODELING_RING_TOOL","edge"),
                         ("ID_MODELING_BRIDGE_TOOL","polygon")):
            with self.assertRaisesRegex(ValueError,"ordered"):request(cmd,mode,"current",{})

    def test_selection_commands_and_live_pages(self):
        class Reader(Worker):
            def exchange_contextual(self,ident,receiver,args):
                super().exchange_contextual(ident,receiver,args)
                return "verified",[self.payload]
        w=Reader();s=ExternalSession(w)
        ids={r["method"]:r["id"] for r in s.rows.values()}
        def invoke(method,*values):
            args={"receiver_id":w.namespace+":e1","arguments":list(values)}
            return s.invoke(ids[method],args)["result"]["value"]
        for cmd in ("MCOMMAND_SELECTGROW","MCOMMAND_SELECTSHRINK","MCOMMAND_SELECTCONNECTED"):
            for mode in ("point","polygon","edge"):
                w.payload=IndexBufferArgument((0,65536,2147483647))
                self.assertEqual(invoke("modeling_command",cmd,mode,"current",{}),list(w.payload.values))
                w.payload=70000
                self.assertEqual(invoke("modeling_command",cmd,mode,[65536],{}),{"count":70000,"mode":mode})
            with self.assertRaises(ValueError):invoke("modeling_command",cmd,"ngon",[1],{})
            with self.assertRaises(ValueError):invoke("modeling_command",cmd,"point",[],{})
        for invalid in (True,4096,2**31,IndexBufferArgument((1,1)),IndexBufferArgument((-1,))):
            w.payload=invalid
            with self.assertRaises(RuntimeError):invoke("modeling_command","MCOMMAND_SELECTGROW","polygon",[0],{})
        w.payload=IndexBufferArgument((70000,70001,70002))
        self.assertEqual(invoke("mesh_selection_slice","edge",69998,4095),{"count":70000,"indices":[70001,70002]})
        self.assertEqual(w.last[1],[3,69998,4095])
        w.payload=IndexBufferArgument((0,))
        self.assertEqual(invoke("mesh_selection_slice","ngon",0,1),{"count":0,"indices":[]})
        for bad in (("all",0,1),("edge",-1,1),("polygon",2**31,1),("point",1,4096),("point",1,False)):
            with self.assertRaises(ValueError):invoke("mesh_selection_slice",*bad)
        for bad in ((),(0,0),(3,1),(2,1,1),(2,1,-1),(2,1,True),(2,1,2**31)):
            w.payload=IndexBufferArgument(bad)
            with self.assertRaises(RuntimeError):invoke("mesh_selection_slice","polygon",0,2)

    def test_independent_face_edit_observer_checks_seam_and_winding(self):
        from host.cinema4d.native_modeling_acceptance import verify_face_edits
        points=[float(v) for i in range(10) for v in (i,i%2,0)]
        source=[0,1,4,3,1,2,5,4,6,7,8,9]
        row={"type":5100,"points":points+points[3:6]+points[12:15],
             "polygons":[3,11,10,0,4,5,2,1,6,7,8,9]}
        verify_face_edits([row],points,source)
        for bad in ([3,4,10,0], [0,10,11,3], [3,10,11,0]):
            with self.assertRaises(RuntimeError):
                verify_face_edits([{**row,"polygons":bad+row["polygons"][4:]}],points,source)
        row["points"][-1]=1.
        with self.assertRaises(RuntimeError):verify_face_edits([row],points,source)

    def test_paged_selection_batch_uses_existing_mcp_tools_and_wire(self):
        import struct
        import tempfile
        from host.cinema4d.native_mcp import NativeProcess,Session
        from host.cinema4d.native_wire import RESULT_HEADER,HEADER
        from host.cinema4d.native_jobs import LocalTools
        from host.cinema4d.scene_mcp import register,BatchItem,GENERIC

        class Fixture(NativeProcess):
            def wait(self,name,limit):
                raw=(self.directory/name.replace("response","request")).read_bytes()
                _,seq,key,receiver,_=HEADER.unpack_from(raw)
                if seq==1:
                    tag,body=1,struct.pack("<i",4225)
                elif seq in (2,3):
                    start=0 if seq==2 else 4095
                    stop=min(start+4095,4225)
                    tag=15
                    body=struct.pack("<Ii"+"i"*(stop-start),1+stop-start,4225,*range(start,stop))
                elif seq==4:
                    # Null selection operand followed by an empty real buffer.
                    self.reuse=raw.endswith(bytes((8,14,0,0,0,0)))
                    tag,body=15,struct.pack("<I",0)
                else:
                    raise AssertionError("unexpected native sequence")
                return RESULT_HEADER.pack(b"OR03",seq,key,receiver,0,tag)+body
            def close(self):pass

        with tempfile.TemporaryDirectory() as tmp:
            directory=Path(tmp)/("omni-"+"e"*32)
            directory.mkdir()
            worker=Fixture(directory,None,external=True)
            session=Session(worker,None,("a"*64,"2027100","b"*64))
            tools=LocalTools()
            session.discovery=ExternalSession(worker)
            register(tools,session,None,namespace=worker.namespace,enabled_opcodes=[],discovery=session.discovery)
            api=tools.functions
            self.assertEqual(set(api),GENERIC)
            def step(query,args):
                row,=api["search_capabilities"](query).capabilities
                self.assertTrue(row["acceptance_only"])
                self.assertFalse(row["runtime_enabled"])
                return BatchItem(capability_id=row["id"],arguments={
                    "receiver_id":worker.namespace+":e1","arguments":args})
            calls=[step("SendModelingCommand",["MCOMMAND_SELECTINVERSE","point",[],{}]),
                   step("BaseSelect::IsSelected",["point",0,4095]),
                   step("BaseSelect::IsSelected",["point",4095,4095]),
                   step("SendModelingCommand",["MCOMMAND_SELECTINVERSE","point","current",{}])]
            results=api["invoke_batch"](calls).structuredContent
            self.assertTrue(results["completed"])
            summary,first,last,empty=[o["result"]["value"] for o in results["outcomes"]]
            self.assertEqual(summary,{"mode":"point","count":4225})
            self.assertEqual(first["indices"]+last["indices"],list(range(4225)))
            self.assertTrue(worker.reuse)
            self.assertEqual(empty,[])
