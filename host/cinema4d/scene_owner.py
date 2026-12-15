"""Owner-thread bridge from reviewed scene capability identities to native wire.

Acceptance only: never enables production routes or manufactures runtime evidence.
The transport authenticates and validates frames before this adapter is called.
"""
import json
import secrets
from capability_registry.scene_catalog import lab_catalog
from capability_registry.genome import generated_routes
from capability_registry.unified import catalog
from capability_registry.linker import Context, Linker, Route
from capability_registry.dispatcher import Dispatcher, Handler
from capability_registry.scene_evidence import report
from host.cinema4d import rpc_lab as rpc

class SceneOwner:
    def __init__(self,executor,manifest,identity,*,start_sequence=0):
        if type(start_sequence) is not int or not 0<=start_sequence<rpc.SCENE_MAX: raise ValueError("invalid initial sequence")
        self.start_sequence=start_sequence
        rows=lab_catalog(manifest)
        sdk,host,binary=identity
        if manifest is not None and manifest["sdk_archive_sha256"]!=sdk:
            raise ValueError("SDK identity mismatch")
        self.rows={r["opcode"]:r for r in rows}
        generated_routes(rows)
        self.session=secrets.token_hex(16)
        self.identity=identity
        self.fixture=manifest is None
        self.counts={}
        self.count=0
        self.closed=False
        permissions=frozenset({"capability:"+r["id"] for r in rows}|{"effect:"+r["effect"] for r in rows})
        scope=frozenset({"isolated_scene_lab"})
        routes=[]
        handlers={}
        for row in rows:
            strategy=row.get("execution_strategy","registered_command")
            route_id="scene.acceptance:"+strategy+":"+row["id"]
            routes.append(Route(row["id"],route_id,strategy,row["effect"],sdk,host,binary,
                "","scene.lab.v1",scope,frozenset(),acceptance_only=True))
            handlers[route_id]=self.handler(executor,row)
        self.dispatcher=Dispatcher(Linker(catalog(rows),routes,acceptance_mode=True),handlers,session_budget=rpc.SCENE_MAX-start_sequence)
        self.dispatcher.open_session(self.session,lambda: Context(sdk,host,binary,self.session,scope,permissions,True))

    def handler(self,executor,row):
        def validate(args):
            if set(args)!={"frame"} or type(args["frame"]) is not list or len(args["frame"])!=rpc.REQ.size:
                return False
            if any(type(v) is not int or not 0<=v<=255 for v in args["frame"]):
                return False
            return rpc.scene_validate(bytes(args["frame"]),self.start_sequence+self.count+1)==row["opcode"]
        def execute(args):
            return {"frame":list(executor(bytes(args["frame"])))}
        def verify(args,result):
            if set(result)!={"frame"}: return False
            rpc.scene_response(bytes(args["frame"]),bytes(result["frame"]))
            return True
        return Handler(validate,execute,verify)

    def execute(self,raw):
        if self.closed: raise ValueError("scene closed")
        op=rpc.scene_validate(raw,self.start_sequence+self.count+1)
        row=self.rows[op]
        request={"id":"scene-"+str(self.start_sequence+self.count+1),"capability":row["id"],
                 "effect":row["effect"],"arguments":{"frame":list(raw)}}
        f=self.dispatcher.submit(self.session,json.dumps(request).encode("utf-8"))
        self.dispatcher.pump(1)
        result=f.result()
        if result["status"]!="verified":
            self.closed=True
            self.dispatcher.close_session(self.session)
            raise RuntimeError("scene dispatch rejected: "+result["status"])
        response=bytes(result["result"]["frame"])
        status,_=rpc.scene_response(raw,response)
        a,b=self.counts.get(op,(0,0))
        self.counts[op]=(a+int(status==0),b+int(status!=0))
        self.count+=1
        if op==10:
            self.closed=True
            self.dispatcher.close_session(self.session)
        return response

    def execution_evidence(self):
        if not self.closed or self.start_sequence: raise ValueError("full acceptance evidence requires a fresh closed scene")
        return report(self.identity,self.counts,fixture=self.fixture)
