import unittest

from host.cinema4d.external_session import ExternalSession
from host.cinema4d.native_wire import IndexBufferArgument,RealBufferArgument,ResourceArgument,Int64Argument,encode_request


class NativeExtensions(unittest.TestCase):
    graph_available=True
    namespace="f"*32
    sequence=0

    def setUp(self):
        self.session=ExternalSession(self)
        self.methods={r["method"]:key for key,r in self.session.rows.items()}

    def exchange_contextual(self,key,receiver,args):
        self.sequence+=1
        encode_request(self.sequence,key,receiver,args)
        self.last=args
        return "verified",self.reply

    def invoke(self,method,receiver,*values):
        row=self.session.rows[self.methods[method]]
        request={"receiver_id":self.namespace+":"+receiver,"arguments":list(values)}
        result=self.session.invoke(row["id"],request)["result"]
        try:from jsonschema import validate
        except ImportError:pass
        else:
            validate(request,row["input_schema"])
            validate(result,row["output_schema"])
        return result["value"]

    def test_camera_and_shader(self):
        self.reply=[ResourceArgument(2)]
        camera=self.invoke("take_camera","document",1)
        self.assertEqual(camera,self.namespace+":e2")
        self.reply=[]
        self.invoke("set_take_camera","document",2,camera)
        self.assertEqual(self.last,[2,ResourceArgument(2)])
        self.invoke("set_take_camera","document",1,None)
        with self.assertRaises(ValueError):self.invoke("take_camera","document",1024)
        self.reply=[ResourceArgument(0x30000001)]
        link=self.invoke("parameter_get","e1","10:133:0",0)
        self.assertEqual(link,{"kind":"shader_link","value":self.namespace+":s805306369"})
        self.reply=[True]
        self.invoke("parameter_set","e1","10:133:0",link,0)
        self.assertEqual(self.last[1],ResourceArgument(0x30000001))
        with self.assertRaises(ValueError):
            self.invoke("parameter_set","e1","10:133:0",{**link,"value":"a"*32+":s805306369"},0)

    def test_typed_curves(self):
        for kind,fields,value in (("int32",[42,-1],42),("real",[2.5,-2],2.5),("vector",[1,-3,2,3],[1,2,3]),
                                  ("time",[1,-4,5],{"numerator":1,"denominator":5})):
            raw=tuple(map(float,[1,24,*fields]+[0]*(8-len(fields))))
            self.reply=[RealBufferArgument((1.,0.,1.,0.,0.,0.)+raw)]
            key=self.invoke("track_curve","a872415233",0,1)["keys"][0]
            self.assertEqual((key["kind"],key["value"]),(kind,value))
            self.reply=[RealBufferArgument(raw+(3.,)+raw[1:])]
            target={"numerator":3,"denominator":24}
            receipt=self.invoke("track_move_key","a872415233",key,target)
            self.assertEqual(receipt["after"],{**key,"time":target})
            self.reply=[True]
            self.invoke("track_delete_key","a872415233",key)
            self.assertEqual(self.last,[RealBufferArgument(raw)])
        with self.assertRaises(ValueError):self.invoke("track_delete_key","a872415233",{**key,"kind":"opaque"})

    def test_array_slices(self):
        for family,raw in (("spline_segment",[4,1]),("spline_tangent",[1.,2.,3.,-1.,-2.,-3.]),
                           ("mesh_uv",[0.]*12),("mesh_weight",[0.75])):
            codec=IndexBufferArgument if family=="spline_segment" else RealBufferArgument
            self.reply=[codec(tuple(raw))]
            self.assertEqual(self.invoke(family+"_slice","e1",70000,1),raw)
            self.reply=[True]
            self.assertTrue(self.invoke(family+"_write","e1",70000,raw))
            self.assertEqual(self.last,[70000,codec(tuple(raw))])
        for family,raw in (("spline_segment",[2,1]),("spline_tangent",[0]*5),("mesh_uv",[0]*11),
                           ("mesh_weight",[1.01]),("mesh_weight",[True])):
            with self.assertRaises(ValueError):self.invoke(family+"_write","e1",0,raw)

    def test_conversion_pages(self):
        self.reply=[70001]
        for command,source,dest in (("MCOMMAND_SELECTPOINTTOPOLY","point","polygon"),
                                    ("MCOMMAND_CONVERTSELECTION","point","polygon"),
                                    ("MCOMMAND_SELECTPOLYTOPOINT","polygon","point")):
            result=self.invoke("modeling_command","e1",command,source,[1,2,3],{})
            self.assertEqual(result,{"count":70001,"mode":dest})
            with self.assertRaises(ValueError):self.invoke("modeling_command","e1",command,dest,[1],{})

    def test_snapshot_pages(self):
        self.reply=[RealBufferArgument((1.,24.,2000.,1999.,1.,*map(float,range(9))))]
        page=self.invoke("pla_slice","a872415233",1,1999,10)
        self.assertEqual(page["handles"],list(range(3,9)))
        self.assertEqual(page["points"],[0,1,2])
        with self.assertRaises(RuntimeError):self.invoke("pla_slice","a872415233",1,1998,10)
        with self.assertRaises(ValueError):self.invoke("pla_slice","a872415233",1,0,455)
        with self.assertRaises(ValueError):self.invoke("cache_points","e1",0,1)
        self.session.evaluated=True
        self.reply=[]
        self.assertIsNone(self.invoke("cache_points","e1",0,1))
        self.reply=[RealBufferArgument((0.,24.,1.,0.,0.,1.,2.,3.))]
        self.assertEqual(self.invoke("deform_cache_points","e1",0,10)["points"],[1,2,3])
        with self.assertRaises(RuntimeError):self.invoke("cache_points","e1",1,1)

    def test_cache_transforms(self):
        self.session.evaluated=True
        matrix=[5.,0.,0.,1.,0.,0.,0.,1.,0.,0.,0.,1.]
        header=[4.,30.,2.,1.,0.,0.,5100.,6.,2.]
        for method in ("cache_points","deform_cache_points"):
            self.reply=[RealBufferArgument(tuple(header+matrix))]
            page=self.invoke(method,"e1",1,{"transforms":240})
            self.assertEqual(self.last,[1,240,3])
            self.assertEqual(page["transforms"][0]["local_matrix"],matrix)
            self.assertEqual(page["transforms"][0]["parent"],0)
            self.reply=[RealBufferArgument((4.,30.,2.,2.))]
            self.assertEqual(self.invoke(method,"e1",2,{"transforms":1})["transforms"],[])
            self.reply=[]
            self.assertIsNone(self.invoke(method,"e1",0,{"transforms":1}))
        for count in (True,0,241,1.5):
            with self.assertRaises(ValueError):self.invoke("cache_points","e1",0,{"transforms":count})
        for i,v in ((0,241.),(1,0.),(2,1.5),(3,0.),(4,1.),(6,.5),(9,float("inf")),(13,1e15)):
            raw=header+matrix
            raw[i]=v
            self.reply=[RealBufferArgument(tuple(raw))]
            with self.assertRaises(RuntimeError):self.invoke("cache_points","e1",1,{"transforms":1})
        self.reply=[RealBufferArgument(tuple(header+matrix[:-1]))]
        with self.assertRaises(RuntimeError):self.invoke("cache_points","e1",1,{"transforms":1})

    def test_cache_faces(self):
        self.session.evaluated=True
        self.reply=[IndexBufferArgument((4,30,1,0,3,0,1,2,2))]
        for name in ("cache_points","deform_cache_points"):
            result=self.invoke(name,"e1",0,{"faces":10})
            self.assertEqual(result["faces"],[0,1,2,2])
            self.assertEqual(self.last,[0,10,True])
        self.reply=[IndexBufferArgument((4,30,1,0,3,0,1,2,3))]
        with self.assertRaises(RuntimeError):self.invoke("cache_points","e1",0,{"faces":10})

    def test_camera_and_instance_values(self):
        for method,reply in (("camera_projection",[1]),("camera_zoom",[1.]),("camera_offset",[1.,0.,0.]),("camera_aperture",[35.])):
            self.reply=reply
            self.assertEqual(self.invoke(method,"e1"),reply[0] if len(reply)==1 else reply)
        self.reply=[RealBufferArgument((1.,0.,0.))]
        self.assertEqual(self.invoke("instance_colors","e1",0,1),[1,0,0])
        self.reply=[True]
        before=[0.]*12
        self.assertTrue(self.invoke("set_instance_matrix","e1",0,before,list(range(12))))
        for bad in (-1,True,174762):
            with self.assertRaises(ValueError):self.invoke("set_instance_matrix","e1",bad,before,before)
        self.reply=[ResourceArgument(0x10000002)]
        self.assertEqual(self.invoke("multipass_child","r268435457"),self.namespace+":r268435458")

    def test_instance_arrays(self):
        self.reply=[ResourceArgument(2)]
        self.assertEqual(self.invoke("instance_reference","e1"),self.namespace+":e2")
        self.reply=[RealBufferArgument(tuple(map(float,range(12))))]
        for source in ("matrix","original","local","deformed"):
            name="instance_"+source+"_slice"
            self.assertEqual(self.invoke(name,"e1",1,1),list(range(12)))
            with self.assertRaises(ValueError):self.invoke(name,"e1",1,342)
            with self.assertRaises(RuntimeError):self.invoke(name,"e1",1,2)

    def test_render_properties(self):
        self.reply=[ResourceArgument(0x10000001)]
        self.assertEqual(self.invoke("effective_take_render_data","document",1),self.namespace+":r268435457")
        self.reply=[ResourceArgument(0)]
        self.assertIsNone(self.invoke("take_render_data","document",1))
        with self.assertRaises(RuntimeError):self.invoke("effective_take_render_data","document",1)
        self.reply=[ResourceArgument(0x10000001)]
        settings=self.invoke("active_render_data","document")
        self.assertEqual(settings,self.namespace+":r268435457")
        self.reply=[ResourceArgument(0x10000002)]
        self.assertEqual(self.invoke("first_video_post","r268435457"),self.namespace+":r268435458")
        self.reply=[ResourceArgument(0)]
        self.assertIsNone(self.invoke("next_multipass","r268435458"))
        self.reply=[ResourceArgument(0x10000003)]
        self.assertEqual(self.invoke("first_multipass","r268435457"),self.namespace+":r268435459")
        self.reply=[ResourceArgument(0)]
        self.assertIsNone(self.invoke("next_video_post","r268435458"))
        self.reply=[True]
        self.assertTrue(self.invoke("parameter_set","r268435458","10:19:0",{"kind":"real","value":4.},0))
        with self.assertRaises(ValueError):self.invoke("mesh_point_count","r268435458")
        with self.assertRaises(ValueError):self.invoke("parameter_get","r268435969","10:19:0",0)

    def test_guarded_blend_channels(self):
        diffuse,shadow="MULTIPASSOBJECT_DIFFUSE","MULTIPASSOBJECT_SHADOW"
        root,node="r268435457","r268435458"
        self.reply=[ResourceArgument(0x10000002)]
        for kind in ("BLEND","MAT_NORMAL","MAT_UV","MOTIONVECTOR"):
            self.assertEqual(self.invoke("insert_multipass",root,"VPBUFFER_"+kind),self.namespace+":"+node)
        self.reply=[False]
        self.assertIs(self.invoke("blend_channel",node,shadow),False)
        self.reply=[]
        self.assertIsNone(self.invoke("set_blend_channel",node,shadow,True,False,True))
        self.assertEqual(self.last,[shadow,True,False,True])
        self.assertIsNone(self.invoke("set_blend_channel",node,diffuse,True,True,False))
        for args in ((diffuse,True,False,False),(shadow,True,False,False),(diffuse,1,True,False),
                     ("MULTIPASSOBJECT_TYPE",True,False,True),(shadow,True,False)):
            with self.assertRaises(ValueError):self.invoke("set_blend_channel",node,*args)
        with self.assertRaises(ValueError):self.invoke("blend_channel","e1",shadow)
        self.reply=[1]
        with self.assertRaises(RuntimeError):self.invoke("blend_channel",node,diffuse)

    def test_variable_data_key_widths(self):
        encoded=list("こんにちは".encode())
        for kind,fields,value in (("matrix",[0,-6,*range(1,12)],list(range(12))),
                                  ("text",[len(encoded),-7,*encoded],"こんにちは"),
                                  ("text",[0,-7],""),
                                  ("int64",[2**31,-5,0,0,0,0,0,0],str(-2**63))):
            raw=tuple(map(float,[1,24,*fields]))
            self.reply=[RealBufferArgument((1.,0.,1.,0.,0.,0.)+raw)]
            key=self.invoke("track_curve","a872415233",0,1)["keys"][0]
            self.assertEqual(key["value"],value)
            self.assertEqual(key["kind"],kind)
            self.reply=[RealBufferArgument(raw+(2.,24.)+raw[2:])]
            self.invoke("track_move_key","a872415233",key,{"numerator":2,"denominator":24})
            self.assertEqual(self.last[0].values,raw)
        for fields in ([2,-7,65],[1,-7,255],[0,-6,1],[2**32,-5,0,0,0,0,0,0]):
            self.reply=[RealBufferArgument(tuple(map(float,[1,0,1,0,0,0,1,24,*fields])))]
            with self.assertRaises(RuntimeError):self.invoke("track_curve","a872415233",0,1)

    def test_inherited_editor_camera(self):
        self.reply=[IndexBufferArgument((0,0x1fffffff))]
        effective=self.invoke("effective_take_camera","document",2)
        self.assertEqual(effective,{"camera":self.namespace+":editor","source_take":0})
        self.reply=[ResourceArgument(0x1fffffff)]
        self.assertEqual(self.invoke("take_camera","document",0),effective["camera"])
        self.reply=[]
        self.invoke("set_take_camera","document",1,effective["camera"])
        self.assertEqual(self.last,[1,ResourceArgument(0x1fffffff)])
        self.reply=[IndexBufferArgument((3,1))]
        with self.assertRaises(RuntimeError):self.invoke("effective_take_camera","document",2)

    def test_named_take(self):
        name="夕方".encode()
        self.reply=[IndexBufferArgument((2,0,1,len(name),*name))]
        self.assertEqual(self.invoke("take_at","document",2),dict(index=2,parent=0,current=True,name="夕方"))
        self.reply=[]
        self.assertIsNone(self.invoke("take_at","document",3))
        for row in ((2,2,0,-1),(2,0,0,1,255),(3,0,0,-1)):
            self.reply=[IndexBufferArgument(row)]
            with self.assertRaises(RuntimeError):self.invoke("take_at","document",2)

    def test_corner_normals_and_tag_receivers(self):
        normals=[0.,0.,1.]*4
        for receiver in ("e1","t536870913"):
            for family,values in (("normal",normals),("uv",[0.]*12),("weight",[0.5])):
                self.reply=[RealBufferArgument(tuple(values))]
                self.assertEqual(self.invoke("mesh_"+family+"_slice",receiver,0,1),values)
                self.reply=[True]
                self.assertTrue(self.invoke("mesh_"+family+"_write",receiver,0,values))
        with self.assertRaises(ValueError):self.invoke("mesh_normal_write","e1",0,[0.]*12)
        with self.assertRaises(ValueError):self.invoke("mesh_point_slice","t536870913",0,1)

    def test_staged_pla(self):
        key=dict(kind="pla",time=dict(numerator=1,denominator=24),value=dict(points=[0.5]*9000,handles=[]))
        destination=dict(numerator=2,denominator=24)
        exchange=self.exchange_contextual
        starts=[]
        def staged(ident,receiver,args):
            starts.append(args[-1])
            self.reply=[self.sequence+1] if args[-1]<8192 else [RealBufferArgument((1.,24.,2.,24.,9005.))]
            return exchange(ident,receiver,args)
        self.exchange_contextual=staged
        changed=self.invoke("track_move_key","a872415233",key,destination)
        self.assertEqual(starts,[0,4096,8192])
        self.assertEqual(changed["before"],key)
        self.assertEqual(changed["after"]["time"],destination)
        self.exchange_contextual=exchange
        self.reply=[0]
        with self.assertRaises(RuntimeError):self.invoke("track_delete_key","a872415233",key)

    def test_large_pla_move(self):
        for points,tangents in ((1361,0),(453,453)):
            raw=(1.,24.,float(points),-9.,float(tangents))+(0.25,)*(3*points+6*tangents)
            self.reply=[RealBufferArgument((1.,0.,1.,0.,0.,0.)+raw)]
            key=self.invoke("track_curve","a872415233",0,1)["keys"][0]
            target={"numerator":2,"denominator":24}
            self.reply=[RealBufferArgument(raw+(2.,24.))]
            change=self.invoke("track_move_key","a872415233",key,target)
            self.assertEqual(change["before"],key)
            self.assertEqual(change["after"]["value"],key["value"])
            for malformed in (raw+(3.,24.),raw[:-1]+(1.,2.,24.),raw):
                self.reply=[RealBufferArgument(malformed)]
                with self.assertRaises(RuntimeError):self.invoke("track_move_key","a872415233",key,target)
            key["value"]["points"].extend([0.]*1048578)
            with self.assertRaises(ValueError):self.invoke("track_delete_key","a872415233",key)

    def test_pla_and_link_keys(self):
        for fields,kind,value in (([2,-9,0,1,2,3,4,5,6],"pla",dict(points=[1,2,3,4,5,6],handles=[])),
                                  ([2,-8,0,0,0,0,0,0],"link",self.namespace+":e2")):
            raw=tuple(map(float,[1,24,*fields]))
            self.reply=[RealBufferArgument((1.,0.,1.,0.,0.,0.)+raw)]
            key=self.invoke("track_curve","a872415233",0,1)["keys"][0]
            self.assertEqual((key["kind"],key["value"]),(kind,value))
            self.reply=[RealBufferArgument(raw+(2.,24.)+raw[2:])]
            self.invoke("track_move_key","a872415233",key,{"numerator":2,"denominator":24})
            self.reply=[True]
            self.invoke("track_delete_key","a872415233",key)
            self.assertEqual(self.last,[RealBufferArgument(raw)])
        with self.assertRaises(ValueError):
            self.invoke("track_delete_key","a872415233",{**key,"value":"b"*32+":e2"})

    def test_nested_container_key(self):
        from host.cinema4d.curve_values import timeline_edit
        entries=[dict(id=7,kind="text",value="abc"),dict(id=7,kind="int32",value=5)]
        entries.append(dict(id=8,kind="container",value=dict(id=9,entries=[dict(id=2,kind="link",value=self.namespace+":e2")])))
        key=dict(time=dict(numerator=1,denominator=24),kind="container",value=dict(id=12,entries=entries))
        raw=timeline_edit(key,[],self.namespace)[0].values
        self.reply=[RealBufferArgument((1.,0.,1.,0.,0.,0.)+raw)]
        self.assertEqual(self.invoke("track_curve","a872415233",0,1)["keys"],[key])
        self.reply=[RealBufferArgument(raw+(2.,24.)+raw[2:])]
        self.invoke("track_move_key","a872415233",key,dict(numerator=2,denominator=24))
        self.reply=[RealBufferArgument((1.,0.,1.,0.,0.,0.)+raw[:-1])]
        with self.assertRaises(RuntimeError):self.invoke("track_curve","a872415233",0,1)

    def test_phong_masks(self):
        self.reply=[True]
        for name in ("BREAKPHONG","UNBREAKPHONG"):
            for selection in ([4],"current"):
                self.invoke("modeling_command","e1","MCOMMAND_"+name,"edge",selection,{})
            with self.assertRaises(ValueError):self.invoke("modeling_command","e1","MCOMMAND_"+name,"edge",[],{})
        self.reply=[IndexBufferArgument((3,))]
        self.assertEqual(self.invoke("modeling_command","e1","MCOMMAND_PHONGTOSELECTION","edge",[],{}),[3])
        for selection in ("current",[3]):
            with self.assertRaises(ValueError):self.invoke("modeling_command","e1","MCOMMAND_PHONGTOSELECTION","edge",selection,{})
        self.reply=[IndexBufferArgument((1,3))]
        self.assertEqual(self.invoke("mesh_selection_slice","e1","phong_break",0,1)["indices"],[3])
        self.assertEqual(self.last[0],7)

    def test_visibility_masks(self):
        for mode,code in (("polygon",5),("point",6)):
            self.reply=[True]
            for command,selection in (("HIDESELECTED",[2]),("HIDEUNSELECTED","current"),("UNHIDE",[]),("HIDEINVERT",[])):
                self.invoke("modeling_command","e1","MCOMMAND_"+command,mode,selection,{})
            with self.assertRaises(ValueError):self.invoke("modeling_command","e1","MCOMMAND_UNHIDE",mode,[1],{})
            self.reply=[IndexBufferArgument((2,0,70000))]
            self.assertEqual(self.invoke("mesh_selection_slice","e1","hidden_"+mode,0,2)["indices"],[0,70000])
            self.assertEqual(self.last[0],code)

    def test_render_container_patch(self):
        raw=RealBufferArgument((-10.,13.,4.,7.,4.,-1.,2.,0.,0.,7.,4.,-2.,0.5,0.,0.))
        self.reply=[raw]
        before=self.invoke("parameter_get","r268435457","10:19:0",0)["value"]
        self.assertEqual([v["id"] for v in before["entries"]],[7,7])
        edit=dict(kind="container_edit",value=dict(before=before,indices=[1],after=dict(kind="real",value=0.75)))
        self.reply=[True]
        self.assertTrue(self.invoke("parameter_set","r268435457","10:19:0",edit,0))
        self.assertEqual(self.last,["10:19:0",0.75,0,IndexBufferArgument((1,)),raw])
        for indices in ([0],[2],[1,0],[-1],[],[True]):
            edit["value"]["indices"]=indices
            with self.assertRaises(ValueError):self.invoke("parameter_set","r268435457","10:19:0",edit,0)

    def test_rig_and_arrays(self):
        tag="t536870913"
        joint=self.namespace+":e2"
        self.reply=[1]
        self.assertEqual(self.invoke("joint_count",tag),1)
        self.assertEqual(self.invoke("add_joint",tag,joint),1)
        self.assertEqual(self.last,[ResourceArgument(2)])
        self.reply=[ResourceArgument(2)]
        self.assertEqual(self.invoke("weight_joint",tag,0),joint)
        self.reply=[.5]
        self.assertEqual(self.invoke("joint_weight",tag,0,2),.5)
        self.reply=[True]
        self.assertTrue(self.invoke("set_joint_weight",tag,0,2,.5,0))
        for invalid in (-1,True,1.1):
            with self.assertRaises(ValueError):self.invoke("set_joint_weight",tag,0,2,.5,invalid)
        with self.assertRaises(ValueError):self.invoke("add_joint",tag,"a"*32+":e2")
        for method,width in (("set_instance_colors",3),("set_instance_matrices",12)):
            self.assertTrue(self.invoke(method,"e1",[],[1]*width))
            self.assertEqual(self.last,[0,RealBufferArgument((1.,)*width)])
            with self.assertRaises(ValueError):self.invoke(method,"e1",[],[1])
            with self.assertRaises(ValueError):self.invoke(method,"e1",[],[])
        self.reply=[]
        self.invoke("remove_joint",tag,joint)

    def test_nested_output_layer(self):
        self.reply=[ResourceArgument(0x10000002)]
        self.assertEqual(self.invoke("insert_multipass_child","r268435457","VPBUFFER_REFLECTION_LAYER"),self.namespace+":r268435458")
        self.assertEqual(self.last,["VPBUFFER_REFLECTION_LAYER"])
        with self.assertRaises(ValueError):self.invoke("insert_multipass_child","r268435457","VPBUFFER_DIFFUSE")
        self.reply=[ResourceArgument(0)]
        with self.assertRaises(RuntimeError):self.invoke("insert_multipass_child","r268435457","VPBUFFER_SPECULAR_LAYER")

    def test_rig_rest_matrix_and_normalized_maps(self):
        tag="t536870913"
        joint=self.namespace+":e2"
        matrix=[0.,0.,0.,1.,0.,0.,0.,1.,0.,0.,0.,1.]
        rest=matrix*4+[1.]
        self.reply=[RealBufferArgument(tuple(rest))]
        self.assertEqual(self.invoke("joint_rest_state",tag,0),rest)
        after=rest.copy();after[48]=2.
        self.reply=[]
        self.assertIsNone(self.invoke("set_joint_rest_state",tag,0,joint,rest,after))
        self.assertEqual(self.last,[0,ResourceArgument(2),RealBufferArgument(tuple(rest+after))])
        with self.assertRaises(ValueError):self.invoke("set_joint_rest_state",tag,0,"a"*32+":e2",rest,after)
        with self.assertRaises(ValueError):self.invoke("set_joint_rest_state",tag,0,joint,rest,rest)
        with self.assertRaises(ValueError):self.invoke("set_joint_rest_state",tag,0,joint,rest,after[:-1])
        self.reply=matrix
        self.assertEqual(self.invoke("weight_geometry_matrix",tag),matrix)
        target=matrix.copy();target[0]=3.
        self.reply=[]
        self.assertIsNone(self.invoke("set_weight_geometry_matrix",tag,matrix,target))
        self.assertEqual(self.last,[RealBufferArgument(tuple(matrix+target))])
        self.reply=[2]
        self.assertEqual(self.invoke("joint_weight_count",tag,0),2)
        self.reply=[-1]
        with self.assertRaises(RuntimeError):self.invoke("joint_weight_count",tag,0)
        self.reply=[RealBufferArgument((3.,2.,6.,4.,.5))]
        self.assertEqual(self.invoke("joint_index_weight",tag,0,2,2046),
                         dict(count=3,offset=2,points=6,entries=[dict(point=4,weight=.5)]))
        self.reply=[RealBufferArgument((0.,0.,6.))]
        self.assertEqual(self.invoke("joint_index_weight",tag,0,0,2)["entries"],[])
        for size in (True,0,2047):
            with self.assertRaises(ValueError):self.invoke("joint_index_weight",tag,0,0,size)
        for raw in ((2.,0.,3.,1.,.5,1.,.5),(1.,0.,3.,3.,.5),(1.,0.,3.,.5,.5),
                    (1.,0.,3.,1.,float("nan")),(1.,0.,3.,1.,1.1),(1.,0.,3.),(1.,1.,3.),(1.,0.,0.)):
            self.reply=[RealBufferArgument(raw)]
            with self.assertRaises(RuntimeError):self.invoke("joint_index_weight",tag,0,0,2)
        self.reply=[RealBufferArgument((5.,2.,.5,0.))]
        self.assertEqual(self.invoke("joint_weight_map",tag,0,2,2),{"count":5,"offset":2,"weights":[.5,0.]})
        self.assertEqual(self.last,[0,2,2])
        self.reply=[RealBufferArgument((5.,5.))]
        self.assertEqual(self.invoke("joint_weight_map",tag,0,5,2),{"count":5,"offset":5,"weights":[]})
        self.reply=[RealBufferArgument((5.,1.,.5,0.))]
        with self.assertRaises(RuntimeError):self.invoke("joint_weight_map",tag,0,2,2)
        self.reply=[RealBufferArgument((5.,2.,.5,1.1))]
        with self.assertRaises(RuntimeError):self.invoke("joint_weight_map",tag,0,2,2)
        with self.assertRaises(ValueError):self.invoke("joint_weight_map",tag,0,-1,2)
        with self.assertRaises(ValueError):self.invoke("joint_weight_map",tag,0,0,4095)
        self.reply=[True]
        maps=dict(joints=[joint,self.namespace+":e3"],total_points=2,joint_index=0,offset=0,before=[.5,0],after=[.25,0])
        self.assertTrue(self.invoke("set_joint_weight_maps",tag,maps))
        self.assertEqual(self.last,[IndexBufferArgument((2,3,2,0,0)),RealBufferArgument((.5,0.,.25,0.))])
        for flag in (True,False):
            self.assertTrue(self.invoke("set_joint_weight_maps",tag,dict(maps,normalize=flag)))
            self.assertEqual(len(self.last),3 if flag else 2)
            if flag:self.assertIs(self.last[-1],True)
        for flag in (1,None,"true"):
            with self.assertRaises(ValueError):self.invoke("set_joint_weight_maps",tag,dict(maps,normalize=flag))
        page=dict(joints=[joint,self.namespace+":e3"],total_points=4096,joint_index=1,offset=2048,before=[0.]*2048,after=[0.]*2048)
        self.assertTrue(self.invoke("set_joint_weight_maps",tag,page))
        self.assertEqual(self.last,[IndexBufferArgument((2,3,4096,1,2048)),RealBufferArgument((0.,)*4096)])
        for invalid in ({**maps,"after":[.25,0,.5]},{**maps,"after":[.25]},
                        {**maps,"joints":[joint,joint]},{**maps,"joints":[joint,"a"*32+":e3"]},
                        {**maps,"after":[True,0]},{**maps,"offset":2},{**maps,"joint_index":2}):
            with self.assertRaises(ValueError):self.invoke("set_joint_weight_maps",tag,invalid)

    def test_field_layers_and_constraint_targets(self):
        path="1000:1350000:0"
        root=[-1,0,0,123,1,2,3,1,0,2,0]
        mask=[0,2,0,125,0,0,1,.5,0,0,0]
        self.reply=[RealBufferArgument(tuple(map(float,[2,0,1]+root+mask)))]
        result=self.invoke("field_layers","e1",path,0,2)
        self.assertEqual(result["layers"][0]["linked"],self.namespace+":e2")
        self.assertEqual(result["layers"][1]["branch"],"mask")
        self.assertEqual(result["layers"][1]["parent"],0)
        self.assertEqual(self.last,[path,0,2])
        self.reply=[]
        self.assertIsNone(self.invoke("set_field_blend","e1",path,1,result,"multiply"))
        self.assertEqual(self.last,[path,1,RealBufferArgument(tuple(map(float,[1]+root+mask))),1])
        self.assertIsNone(self.invoke("append_field_folder","e1",path,result))
        self.assertEqual(self.last[:2],[path,2])
        self.assertIsNone(self.invoke("append_field_folder","e1",path,{"parent":0,"prior":result}))
        self.assertEqual(self.last,[path,2,RealBufferArgument(tuple(map(float,[1]+root+mask))),0])
        with self.assertRaises(ValueError):self.invoke("append_field_folder","e1",path,{"parent":2,"prior":result})
        request={"target":self.namespace+":e2","prior":result}
        self.assertIsNone(self.invoke("append_field_object_layer","e1",path,request))
        self.assertEqual(self.last,[path,2,RealBufferArgument(tuple(map(float,[1]+root+mask))),ResourceArgument(2)])
        request={"target":self.namespace+":e2","prior":{"parent":0,"prior":result}}
        self.assertIsNone(self.invoke("append_field_object_layer","e1",path,request))
        self.assertEqual(self.last,[path,2,RealBufferArgument(tuple(map(float,[1]+root+mask))),0,ResourceArgument(2)])
        with self.assertRaises(ValueError):self.invoke("append_field_object_layer","e1",path,{"target":self.namespace+":t536870913","prior":result})
        with self.assertRaises(ValueError):self.invoke("append_field_object_layer","e1",path,{"target":self.namespace+":e2","prior":{"parent":2,"prior":result}})
        self.assertIsNone(self.invoke("append_field_solid_layer","e1",path,result))
        self.assertEqual(self.last,[path,2,RealBufferArgument(tuple(map(float,[1]+root+mask)))])
        self.assertIsNone(self.invoke("append_field_solid_layer","e1",path,{"parent":0,"prior":result}))
        self.assertEqual(self.last,[path,2,RealBufferArgument(tuple(map(float,[1]+root+mask))),0])
        with self.assertRaises(ValueError):self.invoke("append_field_solid_layer","e1",path,{"parent":2,"prior":result})
        with self.assertRaises(ValueError):self.invoke("field_move_before","e1",path,0,result,1)
        sibling={**result["layers"][0],"index":2,"sibling":1}
        peers={**result,"count":3,"layers":[*result["layers"],sibling]}
        for method,src,dst in (("field_move_before",2,0),("field_move_after",0,2)):
            self.assertIsNone(self.invoke(method,"e1",path,src,peers,dst))
            self.assertEqual(self.last[:2],[path,src])
            self.assertEqual(self.last[-1],dst)
        empty=dict(count=0,offset=0,flags=1,layers=[])
        self.assertIsNone(self.invoke("append_field_folder","e1",path,empty))
        self.assertEqual(self.last,[path,0,RealBufferArgument((1.,))])
        with self.assertRaises(ValueError):self.invoke("set_field_blend","e1",path,0,empty,"normal")
        with self.assertRaises(ValueError):self.invoke("set_field_blend","e1",path,1,result,"unknown")
        with self.assertRaises(ValueError):self.invoke("append_field_folder","e1",path,{**result,"offset":1})
        broken=mask.copy();broken[0]=1
        self.reply=[RealBufferArgument(tuple(map(float,[2,0,1]+root+broken)))]
        with self.assertRaises(RuntimeError):self.invoke("field_layers","e1",path,0,2)
        with self.assertRaises(ValueError):self.invoke("field_layers","e1",path,0,129)
        tag="t536870913";target=self.namespace+":e2"
        self.reply=[True]
        edit={"kind":"constraint_link_edit","value":{"before":None,"after":target}}
        self.assertTrue(self.invoke("parameter_set",tag,"1000:133:0",edit,0))
        self.assertEqual(self.last,["1000:133:0",None,0,ResourceArgument(2)])
        with self.assertRaises(ValueError):self.invoke("parameter_set","e1","1000:133:0",edit,0)
        with self.assertRaises(ValueError):self.invoke("parameter_set",tag,"1000:133:0",{"kind":"link","value":target},0)
        edit["value"]["before"]=target
        with self.assertRaises(ValueError):self.invoke("parameter_set",tag,"1000:133:0",edit,0)
        edit["value"]["after"]="a"*32+":e2"
        with self.assertRaises(ValueError):self.invoke("parameter_set",tag,"1000:133:0",edit,0)

    def test_field_transfer_and_removal_wire(self):
        path="1000:1350000:0"
        root=[-1,0,0,123,1,2,3,1,0,2,0]
        mask=[0,2,0,125,0,0,1,.5,0,0,0]
        self.reply=[RealBufferArgument(tuple(map(float,[2,0,1]+root+mask)))]
        prior=self.invoke("field_layers","e1",path,0,2)
        raw=RealBufferArgument(tuple(map(float,[1]+root+mask)))
        self.reply=[]
        for method in ("field_move_before","field_move_after"):
            self.assertIsNone(self.invoke(method,"e1",path,1,prior,0))
            self.assertEqual(self.last,[path,1,raw,0])
            for src,dst in ((0,1),(1,1),(2,0),(0,2)):
                with self.assertRaises(ValueError):self.invoke(method,"e1",path,src,prior,dst)
        for index in (0,1):
            self.assertIsNone(self.invoke("free_field_subtree","e1",path,index,prior))
            self.assertEqual(self.last,[path,index,raw])
        for bad in ({**prior,"offset":1},{**prior,"count":1},
                    {**prior,"layers":[prior["layers"][0],{**prior["layers"][1],"parent":1}]}):
            with self.assertRaises(ValueError):self.invoke("free_field_subtree","e1",path,0,bad)
        for index in (-1,2,True):
            with self.assertRaises(ValueError):self.invoke("free_field_subtree","e1",path,index,prior)
        empty=dict(count=0,offset=0,flags=1,layers=[])
        with self.assertRaises(ValueError):self.invoke("free_field_subtree","e1",path,0,empty)
        self.session.evaluated=True
        with self.assertRaises(ValueError):self.invoke("free_field_subtree","e1",path,0,prior)

    def test_cache_tree_and_graph_resources(self):
        self.session.evaluated=True
        page=(4,30,2,0,-1,0,100,-1,-1,0,0,101,3,1)
        self.reply=[IndexBufferArgument(page)]
        result=self.invoke("cache_points","e1",0,{"tree":2})
        self.assertIsNone(result["nodes"][0]["point_count"])
        self.assertEqual(result["nodes"][1]["face_count"],1)
        self.assertEqual(self.last,[0,2,2])
        bad=list(page);bad[9]=1
        self.reply=[IndexBufferArgument(tuple(bad))]
        with self.assertRaises(RuntimeError):self.invoke("deform_cache_points","e1",0,{"tree":2})
        self.session.evaluated=False
        graph="g2147483651"
        self.reply=["net.maxon.asset"]
        self.assertEqual(self.invoke("graph_get_id",graph),"net.maxon.asset")
        self.reply=[Int64Argument(2**63-1)]
        self.assertEqual(self.invoke("graph_get_int64",graph),str(2**63-1))
        self.reply=[True]
        self.assertTrue(self.invoke("graph_set_id",graph,"net.maxon.asset"))
        self.assertTrue(self.invoke("graph_set_int64",graph,str(-2**63)))
        self.assertEqual(self.last,[Int64Argument(-2**63)])
        with self.assertRaises(ValueError):self.invoke("graph_set_int64",graph,str(2**63))
        with self.assertRaises(ValueError):self.invoke("graph_set_id",graph,"invalid id")

    def test_nested_cache_and_times(self):
        self.reply=[1.]
        for field in ("min","max","loop_min","loop_max"):
            self.assertEqual(self.invoke("get_"+field+"_time","document"),1.)
        self.session.evaluated=True
        self.reply=[RealBufferArgument((0.,24.,1.,0.,0.,1.,2.,3.))]
        self.assertEqual(self.invoke("cache_points","e1",0,{"points":1,"path":[1,0]})["points"],[1,2,3])
        self.assertEqual(self.last,[0,1,False,IndexBufferArgument((1,0))])
        self.reply=[IndexBufferArgument((4,30,1,0,3,0,1,2,2))]
        self.assertEqual(self.invoke("deform_cache_points","e1",0,{"faces":1,"path":[1]})["faces"],[0,1,2,2])
        for path in ([],[True],[256],[0]*33):
            with self.assertRaises(ValueError):self.invoke("cache_points","e1",0,{"points":1,"path":path})

    def test_read_only_filenames(self):
        raw=tuple(map(float,"雲.exr".encode()))
        item={"kind":"filename","value":"雲.exr"}
        self.reply=[RealBufferArgument((-11.,float(len(raw)),*raw))]
        self.assertEqual(self.invoke("parameter_get","e1","10:1:0",0),item)
        with self.assertRaises(ValueError):self.invoke("parameter_set","e1","10:1:0",item,0)
        self.reply=[RealBufferArgument((1.,0.,1.,0.,0.,0.,1.,24.,float(len(raw)),-11.,*raw))]
        key=self.invoke("track_curve","a872415233",0,1)["keys"][0]
        self.assertEqual(key["kind"],"filename")
        self.assertEqual(key["value"],item["value"])

    def test_output_edits(self):
        self.reply=[ResourceArgument(0x10000002)]
        self.assertEqual(self.invoke("insert_multipass","r268435457","VPBUFFER_DEPTH"),self.namespace+":r268435458")
        self.reply=[ResourceArgument(0x10000003)]
        self.assertEqual(self.invoke("insert_multipass","r268435457","VPBUFFER_REFLECTION_FOLDER"),self.namespace+":r268435459")
        with self.assertRaises(ValueError):self.invoke("insert_multipass","r268435457","unregistered")
        self.reply=[]
        self.invoke("free_multipass","r268435458")

    def test_camera_edits_and_node_version(self):
        self.reply=[35.]
        self.assertEqual(self.invoke("camera_focus","e1"),35.)
        self.reply=[True]
        for name in ("focus","zoom","aperture"):
            method="set_camera_"+name
            self.assertTrue(self.invoke(method,"e1",35,42))
            self.assertEqual(self.last,[35.,42.])
            for bad in (35,-1,0,True):
                with self.assertRaises(ValueError):self.invoke(method,"e1",35,bad)
        self.reply=["1.0"]
        self.assertEqual(self.invoke("graph_node_asset_at","g2147483651",{"version":0}),"1.0")
        self.assertEqual(self.last,[0,True])
        with self.assertRaises(ValueError):self.invoke("graph_node_asset_at","g2147483651",{"version":True})

    def test_larger_animation_budget(self):
        self.reply=[RealBufferArgument((4096.,4096.,1.,0.,0.,0.))]
        self.assertEqual(self.invoke("track_curve","a872415233",4096,1)["keys"],[])
        with self.assertRaises(ValueError):self.invoke("track_curve","a872415233",4097,1)

    def test_graph_connection_pages(self):
        self.reply=[ResourceArgument(0x80000002)]
        self.assertEqual(self.invoke("graph_connection_at","g2147483649",1,0),self.namespace+":g2147483650")
        for pair in ((2,1),(0,512),(True,0)):
            with self.assertRaises(ValueError):self.invoke("graph_connection_at","g2147483649",*pair)

    def test_motion_channels(self):
        with self.assertRaises(ValueError):self.invoke("mo_count","e1",0)
        self.session.evaluated=True
        self.reply=[12]
        self.assertEqual(self.invoke("mo_count","e1",0),12)
        for key,symbol,width in (("matrix","MATRIX",12),("vector","COLOR",3),("real","WEIGHT",1),("long","FLAGS",1)):
            self.reply=[RealBufferArgument((1.,)*width)]
            self.assertEqual(self.invoke("mo_"+key,"e1",0,"MODATA_"+symbol,2,1),[1.]*width)
            with self.assertRaises(ValueError):self.invoke("mo_"+key,"e1",0,"MODATA_"+symbol,0,4096//width+1)
        with self.assertRaises(ValueError):self.invoke("mo_matrix","e1",0,"MODATA_COLOR",0,1)
        self.reply=[RealBufferArgument((1.5,))]
        with self.assertRaises(RuntimeError):self.invoke("mo_long","e1",0,"MODATA_FLAGS",0,1)

    def test_plugin_name_lookup(self):
        self.reply=["Cloner"]
        self.assertEqual(self.invoke("plugin_name","document",100,0),"Cloner")
        self.reply=[]
        self.assertIsNone(self.invoke("plugin_name","document",100,1))
        with self.assertRaises(ValueError):self.invoke("plugin_name","document",0,1)

    def test_material_channels_and_texture_links(self):
        self.reply=[ResourceArgument(0x40000001)]
        self.assertEqual(self.invoke("alloc_material","document","Mmaterial"),self.namespace+":d1073741825")
        self.reply=[True]
        self.assertTrue(self.invoke("material_channel","e1","CHANNEL_COLOR"))
        self.reply=[.5,.25,.125]
        self.assertEqual(self.invoke("material_average","e1","CHANNEL_COLOR"),self.reply)
        self.reply=[]
        self.invoke("set_material_channel","e1","CHANNEL_BUMP",False,True)
        with self.assertRaises(ValueError):self.invoke("set_material_channel","e1","CHANNEL_BUMP",True,True)
        self.reply=[ResourceArgument(2)]
        mat=self.invoke("texture_material","t536870913")
        self.reply=[]
        self.invoke("set_texture_material","t536870913",mat,None)
        self.assertEqual(self.last,[ResourceArgument(2),None])
        with self.assertRaises(ValueError):self.invoke("set_texture_material","t536870913",None,"a"*32+":e1")
