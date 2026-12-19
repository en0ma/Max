"""R007.0 owner-thread execution dispatcher. In-process fixture, no IPC.

Only trusted embedding code supplies session contexts and reviewed handlers.
Requests never carry permission flags, callable names, or native pointers.
"""
from dataclasses import dataclass, field
from collections import deque
from concurrent.futures import Future
from threading import Lock, get_ident
import json
import math
import re
from capability_registry.linker import Linker, Context

MAX_BYTES=16384
REQUEST_ID=re.compile(r"^[A-Za-z0-9_-]{1,64}$")
class ProtocolError(ValueError): pass

def _pairs(pairs):
    out={}
    for k,v in pairs:
        if k in out: raise ProtocolError("duplicate_key")
        out[k]=v
    return out
def _constant(_): raise ProtocolError("nonfinite")
def check_value(v,depth=0,*,max_array=128,max_depth=8):
    if depth>max_depth: raise ProtocolError("depth_limit")
    if v is None or type(v) is bool: return
    if type(v) is int:
        if not -(2**63)<=v<2**63: raise ProtocolError("integer_range")
    elif type(v) is float:
        if not math.isfinite(v): raise ProtocolError("nonfinite")
    elif type(v) is str:
        if len(v.encode("utf-8"))>4096: raise ProtocolError("string_limit")
    elif type(v) is list:
        if len(v)>max_array: raise ProtocolError("array_limit")
        for item in v: check_value(item,depth+1,max_array=max_array,max_depth=max_depth)
    elif type(v) is dict:
        if len(v)>64: raise ProtocolError("object_limit")
        for k,item in v.items():
            if type(k) is not str: raise ProtocolError("invalid_key")
            check_value(k,depth+1,max_array=max_array,max_depth=max_depth); check_value(item,depth+1,max_array=max_array,max_depth=max_depth)
    else: raise ProtocolError("unsupported_type")

@dataclass(frozen=True)
class Request:
    id: str
    capability: str
    effect: str
    arguments_json: str
def parse_request(raw,*,max_bytes=MAX_BYTES,max_array=128,max_depth=8):
    if not isinstance(raw,bytes) or len(raw)>max_bytes: raise ProtocolError("message_limit")
    try:
        obj=json.loads(raw.decode("utf-8"),object_pairs_hook=_pairs,parse_constant=_constant)
        check_value(obj,max_array=max_array,max_depth=max_depth)
    except (UnicodeError, ValueError, RecursionError, OverflowError) as exc:
        raise ProtocolError("invalid_json") from exc
    if type(obj) is not dict or set(obj)!={"id","capability","effect","arguments"}:
        raise ProtocolError("invalid_envelope")
    from capability_registry.linker import ID,EFFECTS
    if not isinstance(obj["id"],str) or not REQUEST_ID.fullmatch(obj["id"]):
        raise ProtocolError("invalid_id")
    if not isinstance(obj["capability"],str) or not ID.fullmatch(obj["capability"]):
        raise ProtocolError("invalid_capability")
    if obj["effect"] not in EFFECTS or type(obj["arguments"]) is not dict:
        raise ProtocolError("invalid_arguments")
    return Request(obj["id"],obj["capability"],obj["effect"],json.dumps(obj["arguments"],allow_nan=False))

@dataclass(frozen=True)
class Handler:
    validate: object
    execute: object
    verify: object
    recovery: bool=False

@dataclass
class Session:
    context_provider: object
    seen: set=field(default_factory=set)
    uncertain: bool=False
    closed: bool=False

class Dispatcher:
    """Construct, register sessions, pump and close only on owner thread.
    submit() can be called by trusted transport threads. No callbacks under lock.
    Session IDs are internal transport-bound keys, NOT authentication tokens.
    """
    def __init__(self,linker,handlers,capacity=32,session_budget=1024,*,max_bytes=MAX_BYTES,max_array=128,max_depth=8):
        if not 1<=capacity<=256 or not 1<=session_budget<=4096: raise ValueError("limits")
        if not 1<=max_bytes<=2*1024*1024 or not 1<=max_array<=16384: raise ValueError("message limits")
        if type(max_depth) is not int or not 8<=max_depth<=12:raise ValueError("message depth limit")
        self.max_bytes=max_bytes; self.max_array=max_array; self.max_depth=max_depth
        self.owner=get_ident()
        self.linker=linker
        self.handlers=dict(handlers)
        self.capacity=capacity
        self.session_budget=session_budget
        self.sessions={}
        self.retired=set()
        self.pending=deque()
        self.lock=Lock()
        self.running=False
    def _owner(self):
        if get_ident()!=self.owner: raise RuntimeError("wrong_owner_thread")
    def open_session(self,session_id,context_provider):
        self._owner()
        if self.running: raise RuntimeError("dispatcher_busy")
        with self.lock:
            if not isinstance(session_id,str) or not session_id or len(session_id)>128 or session_id in self.sessions or session_id in self.retired or len(self.sessions)>=32 or len(self.retired)>=4096:
                raise ValueError("invalid_session")
            self.sessions[session_id]=Session(context_provider)
    def close_session(self,session_id):
        self._owner()
        if self.running: raise RuntimeError("dispatcher_busy")
        with self.lock:
            session=self.sessions.pop(session_id,None)
            if not session: return
            session.closed=True
            self.retired.add(session_id)
            canceled=[(r,f) for s,r,f in self.pending if s==session_id]
            self.pending=deque((s,r,f) for s,r,f in self.pending if s!=session_id)
        for r,f in canceled:
            if f.set_running_or_notify_cancel(): f.set_result(self._response(r,"session_closed"))
    @staticmethod
    def _response(r,status,**extra): return {"id":r.id,"status":status,**extra}
    def submit(self,session_id,raw):
        r=parse_request(raw,max_bytes=self.max_bytes,max_array=self.max_array,max_depth=self.max_depth)
        f=Future()
        reason=None
        with self.lock:
            s=self.sessions.get(session_id)
            if not s or s.closed: reason="session_closed"
            elif r.id in s.seen: reason="duplicate_request"
            elif len(s.seen)>=self.session_budget: reason="session_budget_exhausted"
            elif len(self.pending)>=self.capacity: reason="queue_full"
            else:
                s.seen.add(r.id)
                self.pending.append((session_id,r,f))
        if reason: f.set_result(self._response(r,reason))
        return f
    def pump(self,limit=8):
        self._owner()
        if self.running: raise RuntimeError("reentrant_pump")
        if type(limit) is not int or not 1<=limit<=64: raise ValueError("pump_limit")
        self.running=True
        count=0
        try:
            while count<limit:
                with self.lock:
                    if not self.pending: break
                    sid,r,f=self.pending.popleft()
                    session=self.sessions.get(sid)
                count+=1
                if not f.set_running_or_notify_cancel(): continue
                if not session or session.closed:
                    f.set_result(self._response(r,"session_closed")); continue
                f.set_result(self._dispatch(sid,session,r))
        finally:
            self.running=False
        return count
    def _dispatch(self,sid,s,r):
        try:
            ctx=s.context_provider()
            if not isinstance(ctx,Context) or ctx.session_id!=sid or not ctx.owner_thread:
                return self._response(r,"invalid_host_context")
            decision=self.linker.resolve(r.capability,ctx,r.effect)
            if decision.status!="resolved":
                return self._response(r,"session_quarantined" if s.uncertain else decision.status)
            h=self.handlers.get(decision.route_id)
            if not isinstance(h,Handler): return self._response(r,"handler_unavailable")
            if s.uncertain and not h.recovery: return self._response(r,"session_quarantined")
            args=json.loads(r.arguments_json)
            if not h.validate(args): return self._response(r,"invalid_arguments")
        except Exception:
            return self._response(r,"preparation_failed")
        try:
            result=h.execute(args)
            if not h.verify(args,result): raise RuntimeError("verification_failed")
            check_value(result,max_array=self.max_array,max_depth=self.max_depth)
            encoded=json.dumps(result,allow_nan=False).encode("utf-8")
            if len(encoded)>self.max_bytes: raise ProtocolError("result_limit")
            if h.recovery: s.uncertain=False
            return self._response(r,"verified",result=json.loads(encoded),route=decision.route_id)
        except Exception:
            # After execution starts, no automatic retry or alternate route.
            # Read-only declarations are reviewed claims; quarantine even reads.
            s.uncertain=True
            return self._response(r,"state_uncertain")
