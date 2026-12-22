"""Actual SDK MCP client/server and authenticated socket, fake native scene owner."""
import copy
import struct
import sys
import threading
import unittest
from host.cinema4d import rpc_lab as rpc
from tests.cinema4d.test_preview import png

class SceneTests(unittest.TestCase):
    def test_description_parameters_are_not_implicitly_raw_container_values(self):
        from capability_registry.scene_catalog import contracts
        from capability_registry.scene_schema import compile_models
        rows={row['opcode']:row for row in contracts()}
        self.assertEqual(set(rows[44]['scalar_parameters']),{'sphere.radius'})
        self.assertEqual(set(rows[43]['scalar_parameters']),{'sphere.segments'})
        self.assertIn('light.intensity_permille',rows[18]['scalar_parameters'])
        model,_=compile_models(rows[44])
        with self.assertRaises(ValueError):model.model_validate({
            'object_id':'a'*32+':45','parameter':'light.intensity_permille'})
        # Hand-crafted frames cannot bypass the same selector restriction.
        for selector in (3,4,5,6):
            with self.assertRaises(ValueError):rpc.scene_request(100,44,45,selector)
        raw=rpc.scene_request(100,44,4,1)
        header=rpc.RES.pack(rpc.MAGIC,100,0,1,0,0)
        self.assertEqual(rpc.scene_response(raw,header+struct.pack('<d',75.)),(0,(75.,)))

    def test_absolute_position_contract_preserves_sdk_identity(self):
        from capability_registry.scene_catalog import contracts, lab_catalog, REGISTRY
        rows=contracts()
        absolute=next(row for row in rows if row["opcode"]==11)
        self.assertEqual(absolute["name"],"get_absolute_position")
        self.assertEqual(absolute["id"],REGISTRY["key_for"]("BaseObject::GetAbsPos() const -> Vector"))
        world=next(row for row in rows if row["name"]=="get_global_matrix")
        self.assertEqual(world["native_readback_signature"],"BaseObject::GetMg() const -> Matrix")
        self.assertNotEqual(absolute["id"],world["id"])
        # An old artifact catalog must not silently retain the wrong semantics.
        manifest={"evidence":"scene_reviewed_contracts_sdk_syntax","runtime_enabled":False,
                  "sdk_archive_sha256":"a"*64,"capabilities":[
                      {**row,"syntax_symbols_observed":True if row["native_symbols"] else None}
                      for row in rows]}
        lab_catalog(manifest)
        next(row for row in manifest["capabilities"] if row["opcode"]==11)["name"]="get_world_position"
        with self.assertRaises(ValueError): lab_catalog(manifest)

    def test_composable_session(self):
        self._composable_session()

    def test_world_matrix_must_include_parent_transform(self):
        self._composable_session(corrupt_world=True)

    def _composable_session(self,corrupt_world=False):
        owner=threading.get_ident()
        objects={}
        materials={}
        calls=[]
        snapshot=None
        preview_dimensions=None
        def execute(raw):
            nonlocal snapshot,preview_dimensions
            self.assertEqual(threading.get_ident(),owner)
            _,seq,op,i,x,y,z,index,_=rpc.REQ.unpack(raw)
            calls.append(op)
            status=0
            result=(0,0,0)
            if op==4:
                n=seq
                objects[n]={"kind":i,"parent":x,"pos":(10000,)*3,"size":(200,)*3,"rot":(1000,)*3,"scale":(1000,)*3,"params":{1:100,2:16,3:35,4:1000,5:100,6:0}}
                result=(n,i,x)
            elif op in (19,20):
                k=7 if op==19 else 8
                objects[seq]={"kind":k,"parent":i,"pos":(10000,)*3,"points":[(10000+10*j,10000+j*j,10000) for j in range(x)],"faces":[(0,j+1,j+2) for j in range(y)]}
                result=(seq,k,i)
            elif op==26:
                materials[seq]=(x,y,z)
                result=(seq,0,0)
            elif op==49:
                if i not in materials: status=4
                elif any(o.get("material")==i for o in objects.values()): status=3
                else: del materials[i]; result=(i,0,0)
            elif op in (27,28):
                if i not in materials: status=4
                else:
                    if op==27: materials[i]=(x,y,z)
                    result=materials[i]
            elif op==33:
                if snapshot is not None: status=3
                else: snapshot=copy.deepcopy((objects,materials)); result=(1,0,0)
            elif op in (34,35):
                if snapshot is None: status=3
                else:
                    if op==35:
                        objects.clear(); objects.update(snapshot[0])
                        materials.clear(); materials.update(snapshot[1])
                    snapshot=None
                    result=(1,0,0)
            elif op==10: result=(len(objects),0,0)
            elif op==38: result=(24,0,0)
            elif op==53: result=(1,0,0)
            elif op==42:
                return rpc.RES.pack(rpc.MAGIC,seq,0,1,0,0)+struct.pack("<d",x/24)
            elif i not in objects: status=4
            else:
                obj=objects[i]
                if op in (43,44):
                    val=obj["params"][x]/(1000 if x in (4,6) else 1)
                    return rpc.RES.pack(rpc.MAGIC,seq,0,1,0,0)+struct.pack("<d",val)
                if op==48:
                    from capability_registry.scene_catalog import parameter_mask, OBJECT_KINDS
                    mask=parameter_mask(next(k for k,v in OBJECT_KINDS.items() if v==obj["kind"]))
                    result=(obj["kind"],mask,mask)
                if op==45: result=(obj["parent"],0,0)
                if op==46: result=(next((n for n,v in objects.items() if v["parent"]==i),0),0,0)
                if op==47: result=(next((n for n,v in objects.items() if n>i and v["parent"]==obj["parent"]),0),0,0)
                if op in (39,40,41):
                    pos=[v-10000 for v in obj["pos"]]
                    if op==39 and not corrupt_world:
                        parent=obj["parent"]
                        while parent:
                            p=objects[parent]
                            pos=[a+b-10000 for a,b in zip(pos,p["pos"])]
                            parent=p["parent"]
                    matrix=pos+[1,0,0,0,1,0,0,0,1]
                    return rpc.RES.pack(rpc.MAGIC,seq,0,12,0,0)+struct.pack("<12d",*matrix)
                if op==5: obj["pos"]=(x,y,z)
                if op in (5,6): result=obj["pos"]
                # SDK GetAbsPos is local to the parent; GetMg above composes
                # the hierarchy. No frozen transform is set in this fixture.
                if op==11: result=obj["pos"]
                if op in (7,8):
                    if obj["kind"]!=2: status=3
                    else:
                        if op==7: obj["size"]=(x,y,z)
                        result=obj["size"]
                if op==12: obj["rot"]=(x,y,z)
                if op in (12,13): result=obj["rot"]
                if op==14: obj["scale"]=(x,y,z)
                if op in (14,15): result=obj["scale"]
                if op==9: result=(i,obj["kind"],obj["parent"])
                if op in (51,52):
                    if obj["kind"]!=2 or x!=8: status=3
                    else:
                        if op==51: obj["fillet"]=y
                        result=(x,obj.get("fillet",0),0)
                if op in (17,18):
                    if obj["kind"]!={1:3,2:3,3:4,4:5,5:6,6:9}[x]: status=3
                    else:
                        if op==17: obj["params"][x]=y
                        result=(x,obj["params"][x],0)
                if op==36:
                    if obj["kind"]!=4: status=3
                    else:
                        preview_dimensions=(x,y)
                        result=(x,y,1)
                if op in (31,32):
                    keys=obj.setdefault("keys",{})
                    if obj["kind"]!=3: status=3
                    elif op==32 and y not in keys: status=4
                    else:
                        if op==31: keys[y]=z
                        result=(x,y,keys[y])
                if op==50:
                    if x not in materials: status=4
                    elif obj.get("material")!=x: status=3
                    else: del obj["material"]; result=(x,0,0)
                if op in (29,30):
                    if op==29:
                        if x not in materials: status=4
                        else: obj["material"]=x; result=(x,0,0)
                    elif "material" not in obj: status=3
                    else: result=(obj["material"],0,0)
                if op in (21,22,23,24,25):
                    if obj["kind"] not in (7,8): status=3
                    elif op==25: result=(len(obj["points"]),0,0)
                    elif op in (21,22):
                        if index>=len(obj["points"]): status=3
                        else:
                            if op==21: obj["points"][index]=(x,y,z)
                            result=obj["points"][index]
                    elif obj["kind"]!=7 or index>=len(obj["faces"]) or (op==23 and max(x,y,z)>=len(obj["points"])): status=3
                    else:
                        if op==23: obj["faces"][index]=(x,y,z)
                        result=obj["faces"][index]
                if op==37:
                    if obj["kind"]!=7: status=3
                    else: result=(len(obj["faces"]),0,0)
                if op==16:
                    removed={i}
                    while True:
                        more={n for n,o in objects.items() if o["parent"] in removed}
                        if more<=removed: break
                        removed.update(more)
                    if len(removed)!=x: status=3
                    else:
                        for n in removed: del objects[n]
                        result=(i,len(removed),0)
            return rpc.RES.pack(rpc.MAGIC,seq,status,*result)
        report=rpc.run_exchange(execute,sys.executable,mcp_info={"host":"fixture","version":1,"pid":123},scene=True,preview_bytes=lambda:png(*preview_dimensions))
        if corrupt_world:
            self.assertFalse(report["verified"],report)
            self.assertEqual(calls[-1],39)
            self.assertNotIn(10,calls)
            return
        self.assertTrue(report["verified"],report)
        self.assertTrue(report["session_closed"])
        self.assertEqual(report["batches"],rpc.SCENE_CALLS)
        self.assertEqual(report["routed_batches"],rpc.SCENE_CALLS)
        from capability_registry.scene_evidence import validate
        self.assertTrue(validate(report["capability_execution"],("a"*64,"fixture","b"*64),rpc.SCENE_CALLS,fixture=True))
        self.assertFalse(validate(report["capability_execution"],("a"*64,"fixture","b"*64),rpc.SCENE_CALLS))
        self.assertTrue(all(r["success"]>0 for r in report["capability_execution"]["capabilities"]))
        self.assertEqual(calls,[4,4,4,4,5,5,5,5,7,7,12,14,9,6,11,8,13,15,9,7,4,16,4,9,16,16,17,18,17,18,17,19,21,22,23,24,25,22,4,20,21,22,25,4,4,9,22,17,18,17,18,17,18,26,27,28,29,30,29,4,17,18,31,32,31,32,32,33,5,7,35,6,8,33,5,34,6,33,4,26,29,21,23,27,31,16,35,9,28,32,9,22,37,38,39,40,41,42,43,44,45,46,47,47,48,48,48,51,52,33,51,35,52,51,33,51,52,51,52,52,52,35,33,5,12,14,34,6,13,15,4,4,33,5,16,35,33,16,9,35,9,16,26,33,49,35,28,49,49,33,50,49,35,28,30,33,4,5,12,14,51,6,5,34,16,33,4,5,12,14,35,33,4,16,26,49,35,5,36,36,53,10])
        self.assertEqual(set(objects),{1,2,3,4,32,39,40,44,45,60})
        self.assertEqual(len(objects),rpc.SCENE_OBJECTS)
        self.assertEqual(objects[32]["faces"][1],(1,2,3))
        self.assertEqual(objects[40]["parent"],39)
        self.assertEqual(materials,{54:(200,600,900)})
        self.assertEqual(objects[32]["material"],54)
        self.assertEqual(objects[44]["params"][3],50)
        self.assertEqual(objects[45]["params"][4],750)
        self.assertEqual(objects[39]["params"][5],120)
        self.assertEqual(objects[60]["params"][6],500)
        self.assertEqual(objects[4]["keys"],{0:75,24:100})
        self.assertEqual(objects[45]["pos"],(10000,10400,9800))
        self.assertEqual(objects[3]["size"],(150,300,150))
        self.assertNotIn("material",objects[3])
        self.assertEqual(objects[32]["points"][3],(10030,10100,10020))
    def test_owner_selects_canonical_generated_read_route(self):
        from host.cinema4d.scene_owner import SceneOwner
        from capability_registry.scene_catalog import contracts
        from capability_registry.linker import Context, Linker
        identity=("a"*64,"fixture","b"*64)
        def execute(raw):
            _,seq,op,*_=rpc.REQ.unpack(raw)
            self.assertEqual(op,6)
            return rpc.RES.pack(rpc.MAGIC,seq,0,10000,10000,10000)
        owner=SceneOwner(execute,None,identity)
        row=next(r for r in contracts() if r["opcode"]==6)
        ident=row["id"]
        ctx=Context(*identity,owner.session,frozenset({"isolated_scene_lab"}),
                    frozenset({"capability:"+ident,"effect:read"}),True)
        linker=owner.dispatcher.linker
        self.assertEqual(linker.resolve(ident,ctx).strategy,"generated_cpp")
        self.assertEqual(Linker({"capabilities":list(linker.capabilities.values())},
                               [r for rs in linker.routes.values() for r in rs]).resolve(ident,ctx).status,"no_verified_route")
        raw=rpc.scene_request(1,6,1)
        self.assertEqual(rpc.scene_response(raw,owner.execute(raw)),(0,(10000,10000,10000)))
        self.assertEqual(owner.counts,{6:(1,0)})

    def test_transaction_preflight_transitions(self):
        from host.cinema4d.scene_mcp import transaction_after, Rejected
        self.assertTrue(transaction_after(False,33))
        self.assertTrue(transaction_after(True,5))
        self.assertFalse(transaction_after(True,34))
        self.assertFalse(transaction_after(True,35))
        self.assertFalse(transaction_after(False,36))
        for active,op in ((False,34),(False,35),(True,33),(True,36),(True,10)):
            with self.assertRaises(Rejected): transaction_after(active,op)

    def test_reflection_wire_contract(self):
        from capability_registry.scene_catalog import contracts
        row=next(r for r in contracts() if r["opcode"]==53)
        self.assertEqual(row["execution_strategy"],"reflection")
        self.assertEqual(row["reflection_member"]["member"],"IsPure")
        self.assertFalse(row["runtime_enabled"])
        raw=rpc.scene_request(1,53)
        self.assertEqual(rpc.scene_response(raw,rpc.RES.pack(rpc.MAGIC,1,0,1,0,0)),(0,(1,0,0)))
        with self.assertRaises(ValueError):rpc.scene_request(1,53,1)
        with self.assertRaises(ValueError):rpc.scene_response(raw,rpc.RES.pack(rpc.MAGIC,1,0,0,0,0))

    def test_sequence_and_bounds(self):
        raw=rpc.scene_request(1,4,2)
        self.assertEqual(rpc.scene_validate(raw,1),4)
        with self.assertRaises(ValueError): rpc.scene_validate(raw,2)
        for args in ((rpc.SCENE_MAX+1,4,2),(1,5,1,20001),(1,7,1,0,1,1),(1,4,7),(1,10,1)):
            with self.assertRaises(ValueError): rpc.scene_request(*args)
        with self.assertRaises(ValueError): rpc.scene_response(raw,rpc.RES.pack(rpc.MAGIC,1,6,0,0,0))
    def test_preview_wire(self):
        raw=rpc.scene_request(79,36,44,128,96)
        self.assertEqual(rpc.scene_response(raw,rpc.RES.pack(rpc.MAGIC,79,0,128,96,1)),(0,(128,96,1)))
        for args in ((1,36,0,128,96),(1,36,44,63,96),(1,36,44,128,257),(1,36,44,128,96,1)):
            with self.assertRaises(ValueError): rpc.scene_request(*args)
        with self.assertRaises(ValueError): rpc.scene_response(raw,rpc.RES.pack(rpc.MAGIC,79,0,128,96,0))
    def test_keyframe_and_transaction_wire(self):
        raw=rpc.scene_request(63,31,4,1,0,75)
        self.assertEqual(rpc.scene_response(raw,rpc.RES.pack(rpc.MAGIC,63,0,1,0,75)),(0,(1,0,75)))
        with self.assertRaises(ValueError): rpc.scene_response(raw,rpc.RES.pack(rpc.MAGIC,63,0,1,1,75))
        for args in ((1,31,4,2,0,75),(1,31,4,1,241,75),(1,31,4,1,0,0),(1,32,4,1,0,75),(1,33,1),(1,35,0,1)):
            with self.assertRaises(ValueError): rpc.scene_request(*args)
        for op in (33,34,35):
            raw=rpc.scene_request(1,op)
            self.assertEqual(rpc.scene_response(raw,rpc.RES.pack(rpc.MAGIC,1,0,1,0,0)),(0,(1,0,0)))
            with self.assertRaises(ValueError): rpc.scene_response(raw,rpc.RES.pack(rpc.MAGIC,1,0,0,0,0))
    def test_material_identity_and_color_wire(self):
        raw=rpc.scene_request(54,26,0,1000,0,0)
        self.assertEqual(rpc.scene_response(raw,rpc.RES.pack(rpc.MAGIC,54,0,54,0,0)),(0,(54,0,0)))
        with self.assertRaises(ValueError): rpc.scene_response(raw,rpc.RES.pack(rpc.MAGIC,54,0,53,0,0))
        for args in ((1,26,1,0,0,0),(1,26,0,1001,0,0),(1,27,54,0,1001,0),(1,29,32,0),(1,29,32,54,1),(1,30,32,1)):
            with self.assertRaises(ValueError): rpc.scene_request(*args)
        raw=rpc.scene_request(55,27,54,200,600,900)
        with self.assertRaises(ValueError): rpc.scene_response(raw,rpc.RES.pack(rpc.MAGIC,55,0,200,600,901))
        raw=rpc.scene_request(57,29,32,54)
        with self.assertRaises(ValueError): rpc.scene_response(raw,rpc.RES.pack(rpc.MAGIC,57,0,53,0,0))
        from capability_registry.scene_catalog import contracts
        from capability_registry.scene_schema import compile_models
        row=next(r for r in contracts() if r["opcode"]==29)
        model,_=compile_models(row)
        oid="a"*32+":32"; mid="a"*32+":m54"
        self.assertEqual(model.model_validate({"object_id":oid,"material_id":mid}).material_id,mid)
        with self.assertRaises(ValueError): model.model_validate({"object_id":oid,"material_id":oid})
        with self.assertRaises(ValueError): model.model_validate({"object_id":mid,"material_id":mid})
    def test_parameterized_and_resource_wire(self):
        from capability_registry.scene_catalog import contracts
        from capability_registry.scene_schema import compile_models
        rows={r["opcode"]:r for r in contracts()}
        oid="a"*32+":1"
        for op,selector,name,value in ((43,2,"sphere.segments",24),(44,1,"sphere.radius",75.0)):
            inputs,outputs=compile_models(rows[op])
            inputs.model_validate({"object_id":oid,"parameter":name})
            raw=rpc.scene_request(8,op,1,selector)
            header=rpc.RES.pack(rpc.MAGIC,8,0,1,0,0)
            result=rpc.scene_response(raw,header+struct.pack("<d",value))[1][0]
            self.assertEqual(outputs.model_validate({"value":result}).value,value)
            with self.assertRaises(ValueError): rpc.scene_request(8,op,1,4 if op==43 else 2)
            with self.assertRaises(ValueError): rpc.scene_response(raw,header+struct.pack("<d",0))
        raw=rpc.scene_request(8,43,1,2)
        with self.assertRaises(ValueError): rpc.scene_response(raw,rpc.RES.pack(rpc.MAGIC,8,0,1,0,0)+struct.pack("<d",24.5))
        for op in (45,46,47):
            raw=rpc.scene_request(8,op,1)
            for target in (0,2):
                self.assertEqual(rpc.scene_response(raw,rpc.RES.pack(rpc.MAGIC,8,0,target,0,0)),(0,(target,0,0)))
            for target in (1,8,999):
                with self.assertRaises(ValueError): rpc.scene_response(raw,rpc.RES.pack(rpc.MAGIC,8,0,target,0,0))
            with self.assertRaises(ValueError): rpc.scene_request(8,op,0)
            _,outputs=compile_models(rows[op])
            self.assertEqual(outputs.model_validate({"object_id":""}).object_id,"")

    def test_wide_numeric_wire_and_schema(self):
        from capability_registry.scene_catalog import contracts
        from capability_registry.scene_schema import compile_models
        for op,ident,frame,values,field in ((39,1,0,tuple(float(i) for i in range(12)),"matrix"),(42,0,1,(1/24,),"seconds")):
            row=next(r for r in contracts() if r["opcode"]==op)
            inputs,outputs=compile_models(row)
            inputs.model_validate({"object_id":"a"*32+":101"} if ident else {"frame":frame})
            raw=rpc.scene_request(1,op,ident,frame)
            head=rpc.RES.pack(rpc.MAGIC,1,0,len(values),0,0)
            payload=struct.pack("<"+"d"*len(values),*values)
            self.assertEqual(rpc.scene_payload_size(raw,head),len(payload))
            self.assertEqual(rpc.scene_response(raw,head+payload),(0,values))
            result=values[0] if len(values)==1 else list(values)
            self.assertEqual(outputs.model_validate({field:result}).model_dump(),{field:result})
            for corrupt in (head+payload[:-1],head+payload+b"0",head+struct.pack("<d",float("nan"))+payload[8:],rpc.RES.pack(rpc.MAGIC,1,0,3,0,0)+payload):
                with self.assertRaises(ValueError): rpc.scene_response(raw,corrupt)
            stale=rpc.RES.pack(rpc.MAGIC,1,4,0,0,0)
            self.assertEqual(rpc.scene_response(raw,stale),(4,(0,0,0)))
        with self.assertRaises(ValueError): rpc.scene_request(1,39,0)
        with self.assertRaises(ValueError): rpc.scene_request(1,42,0,241)

    def test_generated_scalar_wire_and_schema(self):
        from capability_registry.scene_catalog import contracts
        from capability_registry.scene_schema import compile_models
        for op,ident,value,field in ((25,1,4,"points"),(37,1,2,"faces"),(38,0,24,"fps")):
            row=next(r for r in contracts() if r["opcode"]==op)
            inputs,outputs=compile_models(row)
            inputs.model_validate({"object_id":"a"*32+":1"} if ident else {})
            self.assertEqual(outputs.model_validate({field:value}).model_dump(),{field:value})
            raw=rpc.scene_request(1,op,ident)
            self.assertEqual(rpc.scene_response(raw,rpc.RES.pack(rpc.MAGIC,1,0,value,0,0)),(0,(value,0,0)))
            with self.assertRaises(ValueError): rpc.scene_request(1,op,0 if ident else 1)
            with self.assertRaises(ValueError): rpc.scene_response(raw,rpc.RES.pack(rpc.MAGIC,1,0,999,0,0))

    def test_geometry_frame_bounds_and_readback(self):
        valid=rpc.scene_request(32,19,1,4,2)
        self.assertEqual(rpc.scene_response(valid,rpc.RES.pack(rpc.MAGIC,32,0,32,7,1)),(0,(32,7,1)))
        for args in ((1,19,0,2,1),(1,19,0,4,3),(1,20,0,1),(1,20,0,3,1),(1,21,1,10000,10000,10000,16),(1,23,1,0,0,1,0),(1,24,1,1,0,0,0),(1,9,1,0,0,0,1)):
            with self.assertRaises(ValueError): rpc.scene_request(*args)
        point=rpc.scene_request(33,21,32,10030,10100,10020,3)
        self.assertEqual(rpc.scene_validate(point,33),21)
        with self.assertRaises(ValueError): rpc.scene_response(point,rpc.RES.pack(rpc.MAGIC,33,0,10030,10100,10021))
        triangle=rpc.scene_request(34,23,32,1,2,3,1)
        self.assertEqual(rpc.scene_response(triangle,rpc.RES.pack(rpc.MAGIC,34,0,1,2,3)),(0,(1,2,3)))
        with self.assertRaises(ValueError): rpc.scene_response(triangle,rpc.RES.pack(rpc.MAGIC,34,0,1,1,3))
    def test_dynamic_parameter_discovery_and_routes(self):
        from capability_registry.scene_catalog import contracts, parameter_names
        from capability_registry.linker import Context
        from host.cinema4d.scene_owner import SceneOwner
        raw=rpc.scene_request(1,48,1)
        self.assertEqual(rpc.scene_response(raw,rpc.RES.pack(rpc.MAGIC,1,0,3,3,1)),(0,(3,3,1)))
        self.assertEqual(parameter_names(3),["sphere.radius","sphere.segments"])
        for result in ((3,4,0),(3,1,2),(1,1,1),(99,0,0)):
            with self.assertRaises(ValueError): rpc.scene_response(raw,rpc.RES.pack(rpc.MAGIC,1,0,*result))
        for args in ((1,48,0),(1,48,1,1)):
            with self.assertRaises(ValueError): rpc.scene_request(*args)
        identity=("a"*64,"fixture","b"*64)
        owner=SceneOwner(lambda raw:rpc.RES.pack(rpc.MAGIC,1,0,3,3,1),None,identity)
        for row in contracts():
            if row["opcode"] not in (7,8,17,18,48): continue
            ctx=Context(*identity,owner.session,frozenset({"isolated_scene_lab"}),
                        frozenset({"capability:"+row["id"],"effect:"+row["effect"]}),True)
            self.assertEqual(owner.dispatcher.linker.resolve(row["id"],ctx,row["effect"]).strategy,"dynamic_parameter")
        self.assertEqual(owner.execute(raw),rpc.RES.pack(rpc.MAGIC,1,0,3,3,1))

    def test_boolean_parameter_wire_and_schema(self):
        from capability_registry.scene_catalog import contracts
        from capability_registry.scene_schema import compile_models
        row=next(r for r in contracts() if r["opcode"]==51)
        inputs,outputs=compile_models(row)
        args={"object_id":"a"*32+":1","parameter":"cube.fillet","value":True}
        self.assertTrue(inputs.model_validate(args).value)
        with self.assertRaises(ValueError): inputs.model_validate({**args,"value":1})
        raw=rpc.scene_request(3,51,1,8,1)
        self.assertEqual(rpc.scene_response(raw,rpc.RES.pack(rpc.MAGIC,3,0,8,1,0)),(0,(8,1,0)))
        self.assertFalse(outputs.model_validate({"parameter":"cube.fillet","value":False}).value)
        for invalid in ((3,51,1,8,2),(3,51,1,7,1),(3,52,1,8,1)):
            with self.assertRaises(ValueError): rpc.scene_request(*invalid)

    def test_scalar_parameter_wire_contract(self):
        from capability_registry.scene_catalog import SCALAR_PARAMETERS
        for p in SCALAR_PARAMETERS.values():
            selector=p["selector"]
            for value in (p["minimum"],p["maximum"]):
                raw=rpc.scene_request(1,17,3,selector,value)
                self.assertEqual(rpc.scene_response(raw,rpc.RES.pack(rpc.MAGIC,1,0,selector,value,0)),(0,(selector,value,0)))
            with self.assertRaises(ValueError): rpc.scene_request(1,17,3,selector,p["maximum"]+1)
            with self.assertRaises(ValueError): rpc.scene_response(raw,rpc.RES.pack(rpc.MAGIC,1,0,selector,p["minimum"]-1,0))
        with self.assertRaises(ValueError): rpc.scene_request(1,18,3,99)
        with self.assertRaises(ValueError): rpc.scene_request(1,18,3,1,100)
    def test_resource_deletion_wire(self):
        raw=rpc.scene_request(8,16,1,3)
        self.assertEqual(rpc.scene_response(raw,rpc.RES.pack(rpc.MAGIC,8,0,1,3,0)),(0,(1,3,0)))
        for result in ((1,1,0),(2,3,0),(1,3,1)):
            with self.assertRaises(ValueError): rpc.scene_response(raw,rpc.RES.pack(rpc.MAGIC,8,0,*result))
        for args in ((8,16,1,0),(8,16,0,1),(8,16,1,rpc.SCENE_MAX+1),(8,49,1,1),(8,49,0)):
            with self.assertRaises(ValueError): rpc.scene_request(*args)
        raw=rpc.scene_request(8,49,1)
        self.assertEqual(rpc.scene_response(raw,rpc.RES.pack(rpc.MAGIC,8,0,1,0,0)),(0,(1,0,0)))

    def test_identity_response_cannot_recycle_deleted_id(self):
        raw=rpc.scene_request(24,4,1,1)
        with self.assertRaises(ValueError): rpc.scene_response(raw,rpc.RES.pack(rpc.MAGIC,24,0,21,1,1))
        self.assertEqual(rpc.scene_response(raw,rpc.RES.pack(rpc.MAGIC,24,0,24,1,1)),(0,(24,1,1)))
        raw=rpc.scene_request(25,16,24,1)
        with self.assertRaises(ValueError): rpc.scene_response(raw,rpc.RES.pack(rpc.MAGIC,25,0,21,0,0))
    def test_transform_wire_and_schema_agree(self):
        from capability_registry.scene_catalog import contracts, vector_codec
        from capability_registry.scene_schema import compile_models
        rows={r["opcode"]:r for r in contracts()}
        oid="a"*32+":1"
        for op in (5,7,12,14):
            row=rows[op]
            field,c=vector_codec(row)
            model,_=compile_models(row)
            lo,hi,bias=c["minimum"],c["maximum"],c["bias"]
            for v in (lo,hi):
                args={"object_id":oid,field:[v]*3}
                model.model_validate(args,strict=True)
                raw=rpc.scene_request(1,op,1,*([v+bias]*3))
                self.assertEqual(rpc.scene_response(raw,rpc.RES.pack(rpc.MAGIC,1,0,*([v+bias]*3))),(0,(v+bias,)*3))
            with self.assertRaises(ValueError): model.model_validate({"object_id":oid,field:[hi+1]*3},strict=True)
            with self.assertRaises(ValueError): rpc.scene_request(1,op,1,*([hi+bias+1]*3))
            with self.assertRaises(ValueError): rpc.scene_response(raw,rpc.RES.pack(rpc.MAGIC,1,0,*([lo+bias]*3)))
    def test_corrupt_transform_readback_quarantines_owner(self):
        from host.cinema4d.scene_owner import SceneOwner
        calls=[]
        def execute(raw):
            calls.append(raw)
            return rpc.RES.pack(rpc.MAGIC,1,0,0,0,0)
        owner=SceneOwner(execute,None,("a"*64,"fixture","b"*64))
        with self.assertRaises(RuntimeError): owner.execute(rpc.scene_request(1,14,1,1000,1000,1000))
        with self.assertRaises(ValueError): owner.execute(rpc.scene_request(2,15,1))
        self.assertEqual(len(calls),1)
    def test_catalog_requires_discovered_symbols_and_never_promotes(self):
        from capability_registry.scene_catalog import build, contracts, lab_catalog
        # Inventory may emit a bare identifier or a full declarator.
        labels=[{"kind":"function_declarator","label":s if s=="InsertObject" else s+"()"} for row in contracts() for s in row["native_symbols"]]
        reflection={"IsPure()","Invoke()"}
        records=[{"header":"frameworks/cinema.framework/source/fixture.h","symbols":[s for s in labels if s["label"] not in reflection]},
                 {"header":"frameworks/core.framework/source/maxon/reflectionbase.h","symbols":[s for s in labels if s["label"] in reflection]}]
        manifest=build(records,"a"*64)
        self.assertEqual(len(lab_catalog(manifest)),50)
        self.assertFalse(manifest["runtime_enabled"])
        save=next(row for row in manifest["capabilities"] if row["name"]=="save_scene")
        self.assertEqual(save["native_symbols"],[])
        self.assertIsNone(save["syntax_symbols_observed"])
        self.assertEqual(save["host_api_symbols"],["c4d.documents.SaveDocument","c4d.documents.LoadDocument"])
        self.assertEqual(save["host_api_verification"],"live_save_reopen_required")
        without_insert=[item for item in records[0]["symbols"] if item["label"]!="InsertObject"]
        with self.assertRaises(ValueError): lab_catalog(build([{**records[0],"symbols":without_insert},records[1]],"a"*64))
        with self.assertRaises(ValueError): lab_catalog(build([records[0]],"a"*64))
        self.assertTrue(all(not row["runtime_enabled"] for row in manifest["capabilities"]))
        with self.assertRaises(ValueError): lab_catalog(build([],"a"*64))
        manifest["capabilities"][0]["opcode"]=99
        with self.assertRaises(ValueError): lab_catalog(manifest)
    def test_direct_create_adapter_before_mcp_serialization(self):
        from host.cinema4d import scene_mcp
        class Server:
            def __init__(self): self.handlers={}
            def add_tool(self,fn,*,name,description): self.handlers[name]=fn
            def tool(self):
                def register(fn): self.handlers[fn.__name__]=fn; return fn
                return register
        class Socket:
            def sendall(self,raw):
                self.raw=raw
            def recv(self,n):
                _,seq,op,i,x,y,z,_,_=rpc.REQ.unpack(self.raw)
                if op!=4: raise AssertionError("unexpected operation")
                return rpc.RES.pack(rpc.MAGIC,seq,0,1,i,x)
        class Session:
            def __init__(self):
                self.lock=threading.Lock()
                self.sock=None
            def connect(self): self.sock=Socket()
            def close(self): self.sock=None
        server=Server()
        scene_mcp.register(server,Session())
        self.assertEqual(set(server.handlers),scene_mcp.GENERIC)
        row=next(r for r in server.handlers["search_capabilities"]("").capabilities if r["name"]=="create_object")
        invoke=server.handlers["invoke_capability"]
        for bad in (None,"unreviewed",True):
            with self.assertRaises(ValueError): invoke(row["id"],{"kind":bad,"parent_id":""})
        result=invoke(row["id"],{"kind":"null","parent_id":""}).structuredContent["result"]
        self.assertEqual(result["kind"],"null")
        self.assertEqual(result["parent_id"],"")
        self.assertTrue(result["object_id"].endswith(":1"))
if __name__=="__main__": unittest.main()

