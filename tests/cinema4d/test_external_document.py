import unittest
from types import SimpleNamespace
from host.cinema4d.external_document import inventory,plan_adoption,quantized

def v(x,y,z):return SimpleNamespace(x=x,y=y,z=z)
class Node:
    def __init__(self,kind,name,child=None,next=None):
        self.kind=kind;self.name=name;self.child=child;self.next=next;self.tags=[];self.tracks=[]
    def GetType(self):return self.kind
    def GetName(self):return self.name
    def GetDown(self):return self.child
    def GetNext(self):return self.next
    def GetTags(self):return self.tags
    def GetCTracks(self):return self.tracks
    def GetUserDataContainer(self):return []
    def GetRelPos(self):return v(1,2,3)
    def GetRelRot(self):return v(0,0,0)
    def GetRelScale(self):return v(1,1,1)
    def GetMg(self):return SimpleNamespace(off=v(1,2,3),v1=v(1,0,0),v2=v(0,1,0),v3=v(0,0,1))
class ExternalTests(unittest.TestCase):
    def test_inspection_and_adoption_preflight(self):
        c4d=SimpleNamespace(Onull=1,Ocube=2,Osphere=3,Tphong=4)
        child=Node(1,"child"); root=Node(1,"root",child)
        doc=SimpleNamespace(GetFirstObject=lambda:root,GetMaterials=lambda:[],GetFps=lambda:24,GetCTracks=lambda:[])
        rows,top,expected,names,matrices=plan_adoption(c4d,doc)
        self.assertEqual(names,{"1":"root","2":"child"})
        self.assertEqual(expected[2]["parent"],1)
        self.assertEqual(expected[1]["position"],(1,2,3))
        self.assertEqual(top,[root])
        self.assertEqual(child.name,"child")
        child.kind=999
        self.assertEqual(inventory(doc)[0][1][1]["type"],999)
        with self.assertRaises(ValueError):plan_adoption(c4d,doc)
        child.kind=1;child.tracks=[1]
        with self.assertRaises(ValueError):plan_adoption(c4d,doc)
    def test_numeric_limits(self):
        self.assertEqual(quantized(.001,-1000,1000,1000),1)
        for x in (float("nan"),True,1.5,10001):
            with self.assertRaises(ValueError):quantized(x,-10000,10000,1)
if __name__=="__main__":unittest.main()
