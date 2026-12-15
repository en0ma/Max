"""Save and independently reload a native-created city; never edit artist documents."""
import json
import os
from pathlib import Path
import runpy

RPC=runpy.run_path(str(Path(__file__).with_name("rpc_lab.py")))

def verify(c4d,doc,layout,name):
    root=doc.GetFirstObject()
    if root is None or root.GetType()!=c4d.Onull or root.GetNext() is not None or root.GetName()!=name:
        raise RuntimeError("city root mismatch")
    obj=root.GetDown()
    for i,(x,h,z,width) in enumerate(layout,1):
        if obj is None or obj.GetType()!=c4d.Ocube or obj.GetDown() is not None or obj.GetName()!=f"Building {i}":
            raise RuntimeError("city hierarchy mismatch")
        size=obj[c4d.PRIM_CUBE_LEN]
        pos=obj.GetRelPos()
        if (size.x,size.y,size.z)!=(width,h,width) or (pos.x,pos.y,pos.z)!=(x,h/2,z):
            raise RuntimeError("city geometry mismatch")
        obj=obj.GetNext()
    if obj is not None: raise RuntimeError("extra city objects")

def execute(raw,nonce,plugin_id):
    import c4d
    layout=RPC["city_layout"](raw)
    doc=c4d.documents.BaseDocument()
    root=c4d.BaseObject(c4d.Onull)
    if root is None: raise RuntimeError("city carrier allocation failed")
    root.SetName("OmniBridge City Challenge "+nonce+" "+raw.hex())
    doc.InsertObject(root)
    c4d.documents.InsertBaseDocument(doc)
    c4d.CallCommand(plugin_id)
    name=root.GetName()
    prefix="OmniBridge City Response "+nonce+" "
    if not name.startswith(prefix) or len(name)!=len(prefix)+48:
        raise RuntimeError("city native receipt missing")
    response=bytes.fromhex(name[len(prefix):])
    RPC["city_response"](raw,response)
    verify(c4d,doc,layout,name)
    root.SetName("OmniBridge City")
    scene=Path(os.environ["OMNI_CITY_SCENE"])
    if scene.exists(): raise RuntimeError("city output already exists")
    if not c4d.documents.SaveDocument(doc,str(scene),c4d.SAVEDOCUMENTFLAGS_DONTADDTORECENTLIST,c4d.FORMAT_C4DEXPORT):
        raise RuntimeError("city save failed")
    loaded=c4d.documents.LoadDocument(str(scene),c4d.SCENEFILTER_OBJECTS,None)
    if loaded is None: raise RuntimeError("city reopen failed")
    verify(c4d,loaded,layout,"OmniBridge City")
    Path(os.environ["OMNI_CITY_RECEIPT"]).write_text(json.dumps({"nonce":nonce,"buildings":len(layout),"saved":True,"reopened":True}),encoding="utf-8")
    print("OmniBridge: city scene saved and reopened",flush=True)
    return response
