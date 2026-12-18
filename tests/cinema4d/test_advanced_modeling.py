import math
import unittest

from capability_registry.external import OBJECT_TYPES
from capability_registry.modeling_commands import COMMANDS, ENUM_VALUES, request
from host.cinema4d.external_session import ExternalSession, PROJECTIONS
from host.cinema4d.native_modeling_cases import cases, settings, check_reopen, verify_case, grid
from host.cinema4d.native_wire import IndexBufferArgument, RealBufferArgument, ResourceArgument, encode_request


class Worker:
    namespace="c"*32
    sequence=0
    reply=True

    def exchange_contextual(self,ident,receiver,args):
        self.sequence+=1
        encode_request(self.sequence,ident,receiver,args)
        self.last=args
        return "verified",[self.reply]


class AdvancedModelingTests(unittest.TestCase):
    def setUp(self):
        self.worker=Worker()
        self.session=ExternalSession(self.worker)
        self.methods={row["method"]:key for key,row in self.session.rows.items()}

    def call(self,method,*args):
        receiver="document" if method=="alloc_object" else "e1"
        return self.session.invoke(self.methods[method],{
            "receiver_id":self.worker.namespace+":"+receiver,"arguments":list(args)})["result"]["value"]

    def test_reviewed_tools_and_licensed_case_payloads(self):
        covered={"MCOMMAND_TRIANGULATE","MCOMMAND_SELECTINVERSE","MCOMMAND_SUBDIVIDE",
                 "MCOMMAND_MAKEEDITABLE","MCOMMAND_CURRENTSTATETOOBJECT","MCOMMAND_DISCONNECT",
                 "MCOMMAND_REVERSENORMALS","MCOMMAND_SELECTGROW","MCOMMAND_SELECTSHRINK","MCOMMAND_SELECTCONNECTED"}
        for label,symbol,mode,selection,options in cases():
            with self.subTest(case=label):
                covered.add(symbol)
                self.worker.reply=True
                if COMMANDS[symbol]["post"]=="detached_polygon":self.worker.reply=ResourceArgument(0x40000001)
                if COMMANDS[symbol]["post"].startswith("selection_"):self.worker.reply=IndexBufferArgument((16,18))
                self.call("modeling_command",symbol,mode,selection,settings(symbol,**options))
                self.assertEqual(self.worker.last[0],symbol)
                self.assertEqual(self.worker.last[2],IndexBufferArgument(tuple(selection)))
                self.assertIsInstance(self.worker.last[3],RealBufferArgument)
        self.assertEqual(covered,set(COMMANDS))
        for row in COMMANDS.values():
            for key,kind,lo,hi in row["settings"]:
                if kind=="enum":
                    self.assertEqual((lo,hi),(0,len(ENUM_VALUES[key])-1))
                    self.assertLessEqual(hi,3)
        self.assertNotIn("ID_MODELING_KNIFE_LINE",COMMANDS)

    def test_lineup_contract_and_expected_geometry(self):
        symbol="MCOMMAND_SPLINE_LINEUP"
        self.assertEqual(request(symbol,"all",[],{}),[])
        for mode,selection in (("point",[1]),("point",[1,3,4]),("point","current"),("all",[1]),("all","current")):
            with self.assertRaises(ValueError):request(symbol,mode,selection,{})
        before=[0.,0.,0.,80.,20.,0.,90.,80.,0.,0.,100.,0.]
        aligned=[0.,0.,0.,0.,20.,0.,0.,80.,0.,0.,100.,0.]
        verify_case("spline_lineup",(before,[]),{"points":aligned})
        for wrong in (before,aligned[:4]+[90.]+aligned[5:],aligned[:-2]+[101.,0.]):
            with self.assertRaises(RuntimeError):
                verify_case("spline_lineup",(before,[]),{"points":wrong})

    def test_selected_spline_cases(self):
        self.assertEqual(request("MCOMMAND_SPLINE_LINEUP","point",[0,1,2],{}),[])
        p=[-20.,-20.,0.,0.,0.,0.,80.,40.,0.,0.,100.,0.,20.,120.,0.]
        aligned=p.copy();aligned[6]=0.
        verify_case("spline_lineup_selected",(p,[]),{"points":aligned})
        wrong=aligned.copy();wrong[0]+=1
        with self.assertRaises(RuntimeError):verify_case("spline_lineup_selected",(p,[]),{"points":wrong})
        h=[-1.,0.,0.,1.,0.,0.]*4
        for symbol in ("EQUALLENGTH","EQUALDIRECTION","HARDINTERPOLATION"):
            self.assertEqual(request("MCOMMAND_SPLINE_"+symbol,"point",[1],{}),[])
            with self.assertRaises(ValueError):request("MCOMMAND_SPLINE_"+symbol,"point",[1,2],{})
        after=h.copy();after[6:12]=[0.]*6
        verify_case("spline_hardinterpolation_selected",(p,h),{"points":p,"handles":after})
        after[0]=2
        with self.assertRaises(RuntimeError):verify_case("spline_hardinterpolation_selected",(p,h),{"points":p,"handles":after})

    def test_custom_profile_requires_an_ordered_normalized_curve(self):
        symbol="ID_XBEVELTOOL"
        params=settings(symbol,MDATA_BEVEL_SHAPING_MODE="MDATA_BEVEL_SHAPING_MODE_USER")
        def bevel(curve,mode="point"):
            return request(symbol,mode,[0],{**params,"MDATA_BEVEL_SHAPING_SPLINE":curve})
        for mode in ("point","edge","polygon"):
            self.assertEqual(bevel([[0,0],[0.25,0.8],[1,1]],mode)[-7:],[3,0,0,0.25,0.8,1,1])
        for curve in ([],[0,1],[[0,1],[0,0]],[[0,1],[0.5,1]],[[0,0],[1,True]],
                      [[0,0],[1,math.nan]],[[0,0],[1,1.01]],[[i/32,0] for i in range(33)]):
            with self.assertRaises(ValueError):bevel(curve)
        with self.assertRaises(ValueError):
            request(symbol,"point",[0],settings(symbol,MDATA_BEVEL_SHAPING_SPLINE=[[0,1],[1,0]]))

    def test_mode_setting_consistency(self):
        for symbol,flag in (("MCOMMAND_UVUNWRAP","MDATA_UVUNWRAP_POLYGON"),
                            ("MCOMMAND_UVWELDRELAX","MDATA_UVWELDRELAX_POLYGON"),
                            ("ID_MODELING_KNIFE_PLANE","MDATA_KNIFEPLANE_SELECTED")):
            options=settings(symbol,**{flag:True})
            request(symbol,"polygon",[1],options)
            with self.assertRaises(ValueError):request(symbol,"all",[],options)
        for offset,segments in ((0,1),(-1,1.5),(1,33),(True,1)):
            symbol="ID_MODELING_EXTRUDE_TOOL"
            with self.assertRaises(ValueError):
                request(symbol,"polygon",[1],settings(symbol,MDATA_EXTRUDE_OFFSET=offset,MDATA_EXTRUDE_SUBDIVISION=segments))
        symbol="MCOMMAND_MIRROR"
        for normal in ([0,0,0],[1,1,0],[0,math.inf,1]):
            with self.assertRaises(ValueError):
                request(symbol,"all",[],settings(symbol,MDATA_MIRROR_VECTOR=normal))
        for pattern in ENUM_VALUES["MDATA_SUBDIVIDE_PATTERN"]:
            request("MCOMMAND_SUBDIVIDE","all",[],settings("MCOMMAND_SUBDIVIDE",
                MDATA_SUBDIVIDE_PATTERN=pattern,MDATA_SUBDIVIDE_SUB=2,MDATA_SUBDIVIDE_HYPER=True))

    def test_empty_argument_schemas_omit_invalid_empty_prefix(self):
        for row in self.session.rows.values():
            schema=row["input_schema"]["properties"]["arguments"]
            if not row["arguments"]:
                self.assertNotIn("prefixItems",schema)
                self.assertEqual(schema["maxItems"],0)
            else:
                self.assertEqual(len(schema["prefixItems"]),len(row["arguments"]))

    def test_search_resolves_reviewed_symbols_only(self):
        from tests.cinema4d.test_mesh_upload import setup
        _,tools,ids=setup()
        for query,method in (("Oremesh","alloc_object"),("MDATA_BEVEL_MITERING_PATCH","modeling_command"),
                             ("TEXTURETAG_PROJECTION_FLAT","mesh_project_uv"),("mesh_uv_slice","mesh_uv_slice")):
            row,=tools["search_capabilities"](query).capabilities
            self.assertEqual(row["id"],ids[method])
            self.assertTrue(row["acceptance_only"])
        self.assertEqual(tools["search_capabilities"]("PRIVATE_UNREVIEWED").capabilities,[])

    def test_projection_and_uv_page(self):
        for kind in PROJECTIONS:
            self.assertTrue(self.call("mesh_project_uv",kind,[0,0,0],[0.,0.,0.],[100,100,100]))
        for kind,scale in (("private",[1,1,1]),(PROJECTIONS[0],[0,1,1]),(PROJECTIONS[1],[1,1,False])):
            with self.assertRaises(ValueError):self.call("mesh_project_uv",kind,[0,0,0],[0,0,0],scale)
        self.worker.reply=RealBufferArgument((0.,)*4092)
        self.assertEqual(len(self.call("mesh_uv_slice",2,341)),4092)
        with self.assertRaises(ValueError):self.call("mesh_uv_slice",2,342)
        with self.assertRaises(RuntimeError):self.call("mesh_uv_slice",2,340)
        self.worker.reply=RealBufferArgument((math.inf,)*12)
        with self.assertRaises(RuntimeError):self.call("mesh_uv_slice",0,1)

    def test_boundary_modes_and_key_frames(self):
        symbol="ID_MODELING_BRIDGE_TOOL"
        options=settings(symbol,MDATA_BRIDGE_RESTRICT=True,MDATA_BRIDGE_USE_SMART_BRIDGE=True)
        request(symbol,"edge",[0,4],options)
        with self.assertRaises(ValueError):request(symbol,"edge",[0,4],settings(symbol))
        with self.assertRaises(ValueError):request(symbol,"polygon",[0,1],options)
        def key(frame):
            return self.session.invoke(self.methods["track_add_key"],{"receiver_id":self.worker.namespace+":a872415233","arguments":[frame,0.75]})
        self.worker.reply=0.75
        self.assertEqual(key(30)["result"]["value"],0.75)
        for frame in (-1,1.5,True,1000001):
            with self.assertRaises(ValueError):key(frame)
        self.worker.reply="1000:19:0|Angle"
        self.assertEqual(self.call("description_at","BENDOBJECT_STRENGTH",0)["path"],"1000:19:0")
        with self.assertRaises(ValueError):self.call("description_at","PRIVATE",0)

    def test_spline_payloads(self):
        self.worker.reply=ResourceArgument(0x40000001)
        def allocate(points,kind):
            return self.session.invoke(self.methods["alloc_spline"],{"receiver_id":self.worker.namespace+":document","arguments":[points,kind]})
        for kind in ("LINEAR","BEZIER","CUBIC","AKIMA","BSPLINE"):
            allocate([0,0,0,1,2,3],kind)
            self.assertEqual(self.worker.last,[RealBufferArgument((0.,0.,0.,1.,2.,3.)),kind])
        for xyz in ([0]*3,[0]*7,[0]*4098,[0]*5+[math.nan]):
            with self.assertRaises(ValueError):allocate(xyz,"LINEAR")
        with self.assertRaises(ValueError):allocate([0]*6,"UNKNOWN")

    def test_live_identifiers_across_receivers(self):
        path="1000:19:0"
        for field in ("CAMERA_FOCUS","LIGHT_BRIGHTNESS","PRIM_TEXT_TEXT","ID_BASEOBJECT_REL_POSITION"):
            self.worker.reply=path+"|"+field
            self.assertEqual(self.call("description_at",{"identifier_at":4095},0),{"path":path,"identifier":field})
            self.assertEqual(self.worker.last,["identifier_at:4095",0])
            self.assertEqual(self.call("description_at","ident:"+field,0)["path"],path)
            self.assertEqual(self.worker.last,["ident:"+field,0])
        self.worker.reply=path+"|"
        self.assertIsNone(self.call("description_at",{"identifier_at":0},0)["identifier"])
        for bad in ("ident:","ident:"+89*"x","ident:X|Y","ident:π",4096,True,
                    {"identifier_at":False},{"identifier_at":4096},{"identifier_at":1,"other":1}):
            with self.assertRaises(ValueError):self.call("description_at",bad,0)

    def test_track_component_transport(self):
        path="903:23:0"
        self.worker.reply=ResourceArgument(0x70000001)
        for index,component in enumerate("xyz"):
            self.call("alloc_track",{"path":path,"component":component})
            self.assertEqual(self.worker.last,[path,index])
        for bad in ("",{},{"path":path},{"path":path,"component":"w"},{"path":"bad","component":"x"},
                    {"path":path,"component":"y","extra":1}):
            with self.assertRaises(ValueError):self.call("alloc_track",bad)

    def test_spline_profiles(self):
        self.worker.reply=ResourceArgument(0x40000001)
        def allocate(profile,kind="BEZIER"):
            return self.session.invoke(self.methods["alloc_spline"],{"receiver_id":self.worker.namespace+":document","arguments":[profile,kind]})
        points=[0,0,0,10,0,0,0,10,0,20,0,0,30,0,0]
        segments=[{"count":3,"closed":True},{"count":2,"closed":False}]
        profile=dict(points=points,segments=segments,handles=list(range(30)))
        allocate(profile)
        self.assertEqual(self.worker.last,[RealBufferArgument(tuple(points)),"BEZIER",
                         IndexBufferArgument((3,1,2,0)),RealBufferArgument(tuple(range(30)))])
        allocate(dict(points=points[:9],segments=segments[:1]),"LINEAR")
        self.assertEqual(self.worker.last[-1],IndexBufferArgument((3,1)))
        allocate(dict(points=[0]*2046,segments=[{"count":682,"closed":True}],handles=[0]*4092))
        with self.assertRaises(ValueError):allocate(profile,"LINEAR")
        for change in (dict(segments=[]),dict(segments=segments[:1]),dict(extra=0),dict(handles=[0]*27),
                       dict(handles=[0]*29+[math.inf]),dict(segments=[dict(count=5,closed=1)]),
                       dict(segments=[dict(count=2,closed=True),segments[0]])):
            with self.assertRaises(ValueError):allocate({**profile,**change})

    def test_kernel_operands_and_factory_names(self):
        self.assertTrue(self.call("mesh_create_ngon",[4,9,6,2,7]))
        self.assertEqual(self.worker.last,[IndexBufferArgument((4,9,6,2,7))])
        for loop in ([],[1,2],[1,2,3,1],[1,2,True],[-1,0,2],list(range(4097))):
            with self.assertRaises(ValueError):self.call("mesh_create_ngon",loop)
        self.assertTrue(self.call("mesh_weld_points",65536,8))
        self.assertEqual(self.worker.last,[65536,8])
        for invalid in ((1,1),(False,1),(-1,1),(1,2**31)):
            with self.assertRaises(ValueError):self.call("mesh_weld_points",*invalid)
        self.worker.reply=ResourceArgument(0x40000001)
        for name in (*OBJECT_TYPES,5159):
            self.assertTrue(self.call("alloc_object",name).endswith(":d1073741825"))
        for invalid in ("Oprivate",True,False,0):
            with self.assertRaises(ValueError):self.call("alloc_object",invalid)

    def test_reopen_checks_actual_values_and_missing_objects(self):
        p,f=grid()
        observed={"faces":f,"points":p,"groups":list(range(9)),"uv":[1.]*108}
        verify_case("projection",(p,f),observed)
        with self.assertRaises(RuntimeError):verify_case("projection",(p,f),{**observed,"uv":[0.]*108})
        def call(method,receiver,*args):
            return {"value":{"first_object":"mesh","get_name":"Advanced projection","next_object":None,
                "mesh_point_count":16,"mesh_face_count":9,"mesh_point_slice":p,"mesh_face_slice":f,
                "mesh_group_slice":observed["groups"],"mesh_uv_slice":observed["uv"]}[method]}
        check_reopen(call,"doc",{"projection":observed})
        with self.assertRaises(RuntimeError):check_reopen(call,"doc",{"projection":{**observed,"uv":[2.]*108}})
        with self.assertRaises(RuntimeError):check_reopen(call,"doc",{"projection":observed,"missing":observed})
