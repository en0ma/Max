import copy
import pickle
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from host.cinema4d.external_editor import ExternalEditor,Rejected,validate_value,VALUE

class Vec:
    def __init__(self,x,y,z):self.x=x;self.y=y;self.z=z
class Node:
    def __init__(self,kind,name):
        self.kind=kind;self.name=name;self.pos=Vec(0,0,0);self.rot=Vec(0,0,0);self.scale=Vec(1,1,1)
        self.child=None;self.next=None;self.tags=[];self.tracks=[]
    def GetName(self):return self.name
    def SetName(self,x):self.name=x
    def GetType(self):return self.kind
    def GetDown(self):return self.child
    def GetNext(self):return self.next
    def GetTags(self):return self.tags
    def GetCTracks(self):return self.tracks
    def GetRelPos(self):return self.pos
    def GetRelRot(self):return self.rot
    def GetRelScale(self):return self.scale
    def SetRelPos(self,x):self.pos=x
    def SetRelRot(self,x):self.rot=x
    def SetRelScale(self,x):self.scale=x
    def GetMg(self):return SimpleNamespace(off=self.pos,v1=Vec(1,0,0),v2=Vec(0,1,0),v3=Vec(0,0,1))
class Point(Node):
    def __init__(self,kind,name):
        super().__init__(kind,name);self.points=[Vec(0,0,0),Vec(1,0,0),Vec(1,1,0),Vec(0,1,0)]
    def GetPointCount(self):return len(self.points)
    def GetPoint(self,i):return self.points[i]
    def GetAllPoints(self):return self.points
    def SetPoint(self,i,v):self.points[i]=v
    def Message(self,x):pass
class Polygon:
    def __init__(self,a,b,c,d):self.a=a;self.b=b;self.c=c;self.d=d
class Mesh(Point):
    def __init__(self):super().__init__(3,"original mesh");self.faces=[Polygon(0,1,2,3)]
    def GetPolygonCount(self):return len(self.faces)
    def GetPolygon(self,i):return self.faces[i]
    def GetAllPolygons(self):return self.faces
    def SetPolygon(self,i,p):self.faces[i]=p
class Material(Node):
    def __init__(self):super().__init__(4,"material");self.color=Vec(.1,.2,.3)
    def __getitem__(self,key):return self.color
    def __setitem__(self,key,v):self.color=v
class Doc:
    def __init__(self):
        self.root=Node(999,"unknown plugin")
        self.root.child=Mesh()
        self.root.next=Node(555,"animated")
        self.root.next.tracks=[1]
        self.materials=[Material()]
    def GetFirstObject(self):return self.root
    def GetMaterials(self):return self.materials
    def GetFps(self):return 30

def save(doc,path,*args):Path(path).write_bytes(pickle.dumps(doc));return True
def load(path,*args):return pickle.loads(Path(path).read_bytes())
def api():
    return SimpleNamespace(Vector=Vec,PointObject=Point,PolygonObject=Mesh,CPolygon=Polygon,
        Mmaterial=4,MATERIAL_COLOR_COLOR=1,MSG_UPDATE=1,SAVEDOCUMENTFLAGS_DONTADDTORECENTLIST=0,
        FORMAT_C4DEXPORT=0,SCENEFILTER_OBJECTS=1,SCENEFILTER_MATERIALS=2,
        documents=SimpleNamespace(SaveDocument=save,LoadDocument=load))

class ExternalEditorTests(unittest.TestCase):
    def test_parameter_value_preserves_integer_and_boolean(self):
        self.assertIs(type(validate_value(12,VALUE)),int)
        self.assertIs(type(validate_value(True,VALUE)),bool)
        with self.assertRaises(Rejected):validate_value(float("nan"),VALUE)

    def test_preserving_complex_file_and_rollback(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"source.c4d";save(Doc(),path);original=path.read_bytes()
            editor=ExternalEditor.open(api(),path,Path(tmp)/"output",rules={})
            call=lambda operation,**args:editor.invoke(editor.by_name[operation],args)
            info=call("inventory")
            self.assertEqual(info["fps"],30)
            unknown,mesh,animated=[r["object_id"] for r in info["objects"]]
            material=info["materials"][0]["material_id"]
            self.assertEqual(info["objects"][0]["name"],"unknown plugin")
            with self.assertRaises(Rejected):call("rename_object",object_id=unknown,name="new")
            call("begin_edit_transaction")
            call("set_transform",object_id=unknown,position=[1.25,2.5,3.75],rotation=[0,0,0],scale=[1,1,1])
            call("rename_object",object_id=mesh,name="renamed")
            call("set_point",object_id=mesh,index=0,value=[.125,.25,.5])
            call("set_polygon",object_id=mesh,index=0,indices=[0,2,1,3])
            call("set_material_color",material_id=material,value=[.4,.5,.6])
            with self.assertRaises(Rejected):call("set_transform",object_id=animated,position=[1,2,3],rotation=[0,0,0],scale=[1,1,1])
            with self.assertRaises(Rejected):call("get_transform",object_id="other:1")
            call("rollback_edit_transaction")
            self.assertEqual(call("get_point",object_id=mesh,index=0)["value"],[0,0,0])
            self.assertEqual(call("get_polygon",object_id=mesh,index=0)["indices"],[0,1,2,3])
            self.assertEqual(call("get_material_color",material_id=material)["value"],[.1,.2,.3])
            self.assertEqual(call("inventory")["objects"][1]["name"],"original mesh")
            call("begin_edit_transaction")
            call("set_point",object_id=mesh,index=0,value=[.125,.25,.5])
            call("commit_edit_transaction")
            receipt=call("save_scene")
            self.assertTrue(receipt["verified"])
            self.assertEqual(path.read_bytes(),original)
            loaded=load(Path(tmp)/"output"/(receipt["checkpoint_id"]+".c4d"))
            self.assertEqual(loaded.root.GetName(),"unknown plugin")
            self.assertEqual(loaded.root.next.GetCTracks(),[1])
            self.assertEqual(loaded.GetFps(),30)
            self.assertEqual(loaded.root.child.GetPoint(0).x,.125)

if __name__=="__main__":unittest.main()
