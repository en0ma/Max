"""Owner-thread scoped leases for SDK-owned nested resources.

Objects/materials retain durable IDs. Tags, shaders, tracks, curves and keys
are *leases*: no raw pointer crosses the boundary, and no lease survives a
write, document swap or session close. Reacquire from the owning resource.
"""
from dataclasses import dataclass
import secrets
import copy
MAX_LEASES=4096

@dataclass(frozen=True)
class Lease:
    owner_id:str
    kind:str
    ordinal:int
    native:object
    document:object
    method_id:str|None=None
    arguments:tuple=()
    result_index:int|None=None

class ResourceLeases:
    def __init__(self,editor):
        self.editor=editor;self.next_id=1;self.rows={}
        # A checkpoint can restore the same durable namespace. Never reuse
        # a lease identity from an earlier editor instance.
        self.epoch=secrets.token_hex(8)
    def invalidate(self):
        self.rows.clear()
    def _children(self,owner,kind):
        from host.cinema4d.external_editor import Rejected
        out=[]
        def add(family,node):
            if node is None or len(out)>=MAX_LEASES:raise Rejected("nested resource budget or null member")
            if any(other==node for _,other in out):raise Rejected("duplicate nested resource")
            out.append((family,node))
        def array(family,method):
            get=getattr(owner,method,None)
            if callable(get):
                values=get()
                if len(values)>MAX_LEASES:raise Rejected("nested resource budget")
                for native in values:add(family,native)
        def shaders(first):
            while first is not None:
                add("shader",first)
                first=first.GetNext()
        if kind in ("object","material","tag","shader"):
            if kind=="object":array("tag","GetTags")
            array("track","GetCTracks")
            first=getattr(owner,"GetFirstShader",None)
            if callable(first):shaders(first())
            if kind=="shader":
                child=getattr(owner,"GetDown",None)
                if callable(child):shaders(child())
        elif kind=="track":
            value_category=getattr(self.editor.c4d,"CTRACK_CATEGORY_VALUE",None)
            if value_category is None or owner.GetTrackCategory()!=value_category:return out
            curve=owner.GetCurve()
            if curve is not None:add("curve",curve)
        elif kind=="curve":
            count=owner.GetKeyCount()
            if type(count) is not int or not 0<=count<=MAX_LEASES:raise Rejected("curve key budget")
            for i in range(count):add("key",owner.GetKey(i))
        return out
    def resolve(self,ident,depth=0):
        from host.cinema4d.external_editor import Rejected
        self.editor.check()
        if depth>8:raise Rejected("nested resource depth")
        if type(ident) is not str:raise Rejected("invalid resource lease")
        if ident==self.editor.namespace+":d":return self.editor.doc,"document"
        if not ident.startswith(self.editor.namespace+":r"):
            material=ident.startswith(self.editor.namespace+":m")
            return self.editor.locate(ident,material),"material" if material else "object"
        row=self.rows.get(ident)
        if row is None or row.document is not self.editor.doc:raise Rejected("stale nested resource lease")
        if row.method_id is not None:
            from host.cinema4d.native_call_family import raw_read
            method=self.editor.rows.get(row.method_id)
            if method is None:raise Rejected("nested getter no longer installed")
            native=raw_read(self.editor,row.owner_id,method,list(copy.deepcopy(row.arguments)),depth+1)
            if row.result_index is not None:
                if type(native) not in (list,tuple) or not 0<=row.result_index<len(native):raise Rejected("native borrowed array member disappeared")
                native=native[row.result_index]
            if native is None or native!=row.native:raise Rejected("native borrowed identity changed")
            return native,row.kind
        parent,kind=self.resolve(row.owner_id,depth+1)
        children=self._children(parent,kind)
        if row.ordinal>=len(children):raise Rejected("nested resource disappeared")
        family,native=children[row.ordinal]
        if family!=row.kind or native!=row.native:raise Rejected("nested resource identity changed")
        return native,family
    def root_id(self,ident):
        from host.cinema4d.external_editor import Rejected
        self.resolve(ident)
        for _ in range(9):
            if not ident.startswith(self.editor.namespace+":r"):return ident
            row=self.rows.get(ident)
            if row is None:raise Rejected("stale native lease")
            ident=row.owner_id
        raise Rejected("native resource depth")
    def borrow(self,owner_id,method,args,native,*,index=None):
        from host.cinema4d.external_editor import Rejected
        self.resolve(owner_id)
        if len(self.rows)>=MAX_LEASES or self.next_id>0xffffffff:raise Rejected("nested lease budget")
        family=method["result"].split(":")[1]
        found=[ident for ident,row in self.rows.items() if row.owner_id==owner_id and row.method_id==method["id"]
               and row.arguments==tuple(args) and row.result_index==index and row.native==native]
        if len(found)>1:raise RuntimeError("ambiguous borrowed identity")
        if found:return found[0]
        ident=self.editor.namespace+":r"+self.epoch+"-"+str(self.next_id);self.next_id+=1
        self.rows[ident]=Lease(owner_id,family,-1,native,self.editor.doc,method["id"],tuple(copy.deepcopy(args)),index)
        try:self.resolve(ident)
        except Exception:
            self.rows.pop(ident,None);raise
        return ident
    def list(self,owner_id,offset,limit):
        from host.cinema4d.external_editor import Rejected
        owner,kind=self.resolve(owner_id)
        if not 0<=offset<=MAX_LEASES or not 1<=limit<=128:raise Rejected("nested resource page")
        children=self._children(owner,kind)
        page=[]
        for ordinal in range(offset,min(offset+limit,len(children))):
            family,node=children[ordinal]
            found=[ident for ident,row in self.rows.items() if row.owner_id==owner_id and
                   row.ordinal==ordinal and row.kind==family and row.native==node]
            if len(found)>1:raise RuntimeError("ambiguous nested resource lease")
            if found:ident=found[0]
            else:
                if len(self.rows)>=MAX_LEASES or self.next_id>0xffffffff:raise Rejected("nested lease budget")
                ident=self.editor.namespace+":r"+self.epoch+"-"+str(self.next_id);self.next_id+=1
                self.rows[ident]=Lease(owner_id,family,ordinal,node,self.editor.doc)
            name=getattr(node,"GetName",None);native_type=getattr(node,"GetType",None)
            entry={"resource_id":ident,"owner_id":owner_id,"family":family,"lifetime":"until_next_write"}
            if callable(name):
                value=name()
                if type(value) is not str or len(value)>4096:raise Rejected("nested resource name")
                entry["name"]=value
            if callable(native_type):
                value=native_type()
                if type(value) is not int:raise Rejected("nested resource type")
                entry["type"]=value
            page.append(entry)
        return {"resources":page,"total":len(children),
                "next_offset":offset+limit if offset+limit<len(children) else None,"durable":False}
