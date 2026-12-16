"""Acceptance-only external SDK adapter through the common owner dispatcher."""
import json
import secrets
from capability_registry.unified import catalog,select
from capability_registry.linker import Context,Linker,Route
from capability_registry.dispatcher import Dispatcher,Handler

class ExternalOwner:
    def __init__(self,editor,identity,*,permissions=None):
        from host.cinema4d.external_editor import Rejected
        editor.check()
        self.editor=editor
        self.session=secrets.token_hex(16)
        sdk,host,binary=identity
        scope=frozenset({"isolated_scene_lab","external_document"})
        inventory=catalog(external=list(editor.rows.values()))
        self.rows={r["id"]:r for r in select(inventory,"external")}
        if set(editor.rows)!=set(self.rows): raise ValueError("external contract mismatch")
        permitted=frozenset({"capability:"+r["id"] for r in self.rows.values()}|{"effect:"+r["effect"] for r in self.rows.values()})
        permissions=permitted if permissions is None else frozenset(permissions)&permitted
        routes=[];handlers={}
        for row in self.rows.values():
            ident=row["id"]; route_id="external.acceptance:"+ident
            recovery=row["name"]=="rollback_edit_transaction"
            def validate(args,ident=ident,recovery=recovery):
                if recovery and editor.transaction is None: return False
                try: editor.prepare(ident,args); return True
                except Rejected: return False
            def execute(args,ident=ident,recovery=recovery):
                try:
                    result=editor.invoke(ident,args)
                except Rejected:
                    if editor.uncertain or recovery: raise
                    return {"status":"rejected"}
                return {"status":"ok","value":result}
            def verify(args,result,recovery=recovery):
                if recovery:
                    return result=={"status":"ok","value":{"active":False}} and not editor.uncertain and editor.transaction is None
                return (result=={"status":"rejected"} and not editor.uncertain) or (
                    result.get("status")=="ok" and type(result.get("value")) is dict and not editor.uncertain)
            routes.append(Route(ident,route_id,"sdk_python",row["effect"],sdk,host,binary,"",
                row.get("local_review_id","external.lab.v1"),scope,frozenset(),acceptance_only=True))
            handlers[route_id]=Handler(validate,execute,verify,recovery=recovery)
        self.dispatcher=Dispatcher(Linker(inventory,routes,acceptance_mode=True),handlers,
            session_budget=4096,max_bytes=2*1024*1024,max_array=16384,max_depth=12)
        self.dispatcher.open_session(self.session,lambda:Context(sdk,host,binary,self.session,scope,permissions,True))
        self.count=0
    def invoke(self,ident,args):
        from host.cinema4d.external_editor import Rejected
        self.editor.check()
        row=self.rows.get(ident)
        if row is None: raise Rejected("unknown external capability")
        self.count+=1
        request={"id":"external-"+str(self.count),"capability":ident,"effect":row["effect"],"arguments":args}
        future=self.dispatcher.submit(self.session,json.dumps(request,allow_nan=False).encode())
        self.dispatcher.pump(1)
        response=future.result()
        if response["status"]=="verified":
            result=response["result"]
            if result["status"]=="rejected": raise Rejected("external capability rejected")
            return result["value"]
        if response["status"] in ("state_uncertain","session_quarantined"):
            raise RuntimeError(response["status"])
        raise Rejected(response["status"])
    def close(self):
        self.dispatcher.close_session(self.session)
