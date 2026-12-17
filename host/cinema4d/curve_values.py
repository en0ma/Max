"""Typed numeric curve snapshots and exact key times on the existing track lease."""
from fractions import Fraction
import math
from host.cinema4d.native_wire import TimeArgument,RealBufferArgument,valid_time,utf8_bytes

MODES=("SPLINE","LINEAR","STEP")
MAX_KEYS=512
PAGE=256

def record(**fields):
    return {"type":"object","properties":fields,"required":list(fields),"additionalProperties":False}

def schemas(arguments,results,time):
    number=arguments["real"]
    timing=record(time=time,value=number)
    arguments["key_frame"]={"oneOf":[arguments["key_frame"],time]}
    arguments["key_value"]={"oneOf":[number,record(value=number,interpolation={"enum":list(MODES)}),
        record(value=number,interpolation={"const":"SPLINE"},left=timing,right=timing)]}
    arguments["key_offset"]={"type":"integer","minimum":0,"maximum":MAX_KEYS}
    arguments["key_count"]={"type":"integer","minimum":1,"maximum":PAGE}
    integer={"type":"integer"}
    tangent=record(time=time,value={"type":"number"})
    key=record(time=time,value={"type":"number"},interpolation={"enum":list(MODES)},left=tangent,right=tangent)
    bounded=record(time=time,value=number,interpolation={"enum":list(MODES)},left=timing,right=timing)
    arguments["numeric_key"]=bounded
    arguments["key_time"]=time
    data={"oneOf":[record(time=time,kind={"const":name},value=schema) for name,schema in (
        ("int32",{"type":"integer","minimum":-2147483648,"maximum":2147483647}),
        ("real",{"type":"number"}),("vector",{"type":"array","items":{"type":"number"},"minItems":3,"maxItems":3}),
        ("time",time),("int64",{"type":"string","pattern":"^-?(0|[1-9][0-9]{0,18})$"}),
        ("matrix",{"type":"array","items":{"type":"number"},"minItems":12,"maxItems":12}),
        ("text",{"type":"string","maxLength":94}))]}
    arguments["timeline_key"]={"oneOf":[bounded,data]}
    key={"oneOf":[key,data]}
    results["key_change"]=record(before=key,after=key)
    results["curve_page"]=record(count=integer,next_offset={"type":["integer","null"]},before=integer,after=integer,
        evaluation=integer,curve_present={"type":"boolean"},keys={"type":"array","items":key,"maxItems":PAGE})

def rational(value):
    if type(value) is not dict or value.keys()!={"numerator","denominator"}:raise ValueError("expected exact time")
    t=TimeArgument(**value)
    if not valid_time(t):raise ValueError("invalid time")
    return t

def number(value):
    if type(value) not in (int,float) or not -1e9<=value<=1e9:raise ValueError("key value")
    return float(value)

def encode(frame,value):
    if type(frame) is int:
        if not 0<=frame<=1000000:raise ValueError("key frame")
    else:
        frame=rational(frame)
        if frame.numerator<0:raise ValueError("negative time")
    if type(value) is not dict:return [frame,number(value)]
    if value.keys() not in ({"value","interpolation"},{"value","interpolation","left","right"}) or value["interpolation"] not in MODES:
        raise ValueError("invalid numeric key")
    args=[frame,number(value["value"]),value["interpolation"]]
    if "left" in value:
        if args[2]!="SPLINE":raise ValueError("handles require spline interpolation")
        for side in ("left","right"):
            handle=value[side]
            if type(handle) is not dict or handle.keys()!={"time","value"}:raise ValueError("invalid handle")
            t=rational(handle["time"])
            if (side=="left" and t.numerator>0) or (side=="right" and t.numerator<0):raise ValueError("handle direction")
            args.append(t)
        args.append(RealBufferArgument((number(value["left"]["value"]),number(value["right"]["value"]))))
    return args

def decode(result,offset,size):
    if len(result)!=1 or type(result[0]) is not RealBufferArgument:raise RuntimeError("curve receipt")
    data=result[0].values
    if len(data)<6 or any(type(v) is not float or not math.isfinite(v) for v in data):raise RuntimeError("curve values")
    def integer(v):
        if not v.is_integer() or abs(v)>2**53-1:raise RuntimeError("curve integer")
        return int(v)
    def time(n,d):
        n,d=integer(n),integer(d)
        if d<=0:raise RuntimeError("curve denominator")
        return {"numerator":n,"denominator":d}
    count,start,present,before,after,evaluation=map(integer,data[:6])
    if (start!=offset or not 0<=start<=count<=MAX_KEYS or present not in (0,1) or count and not present
            or len(data)>4096):raise RuntimeError("curve shape")
    keys=[]
    previous=None
    i=6
    for _ in range(min(size,count-start)):
        if i+4>len(data):raise RuntimeError("short key record")
        n,d,v,mode=data[i:i+4]
        width=15 if mode==-6 else 4+integer(v) if mode==-7 else 10
        if width<4 or i+width>len(data):raise RuntimeError("curve record width")
        fields=data[i+4:i+width]
        i+=width
        at=time(n,d)
        current=Fraction(at["numerator"],at["denominator"])
        if previous is not None and current<=previous:raise RuntimeError("key order")
        previous=current
        if mode==-7:
            try:
                if any(not 0<=x<=255 for x in fields):raise ValueError("byte")
                text=bytes(integer(x) for x in fields).decode("utf-8")
                utf8_bytes(text)
            except ValueError as exc:raise RuntimeError("invalid text key") from exc
            keys.append(dict(time=at,kind="text",value=text))
            continue
        if mode==-6:
            keys.append(dict(time=at,kind="matrix",value=[v,*fields]))
            continue
        ln,ld,lv,rn,rd,rv=fields
        if mode==-5:
            hi,lo=integer(v),integer(ln)
            if not 0<=hi<2**32 or not 0<=lo<2**32 or any(fields[1:]):raise RuntimeError("int64 key")
            value=(hi<<32)+lo
            keys.append(dict(time=at,kind="int64",value=str(value if value<2**63 else value-2**64)))
            continue
        if integer(mode) in (-1,-2,-3,-4):
            kind=("int32","real","vector","time")[-int(mode)-1]
            payload=[v,ln,ld,lv,rn,rd,rv]
            if any(payload[{"int32":1,"real":1,"vector":3,"time":2}[kind]:]):raise RuntimeError("data key padding")
            value=integer(v) if kind=="int32" else time(v,ln) if kind=="time" else payload[:3] if kind=="vector" else v
            if kind=="int32" and not -2**31<=value<2**31:raise RuntimeError("data key range")
            keys.append(dict(time=at,kind=kind,value=value))
            continue
        if integer(mode) not in range(len(MODES)):
            raise RuntimeError("curve order or interpolation")
        keys.append(dict(time=at,value=v,interpolation=MODES[int(mode)],left=dict(time=time(ln,ld),value=lv),
                         right=dict(time=time(rn,rd),value=rv)))
    if i!=len(data):raise RuntimeError("curve trailing fields")
    end=start+len(keys)
    return dict(count=count,next_offset=end if end<count else None,before=before,after=after,evaluation=evaluation,
                curve_present=bool(present),keys=keys)

def key_buffer(key):
    if type(key) is not dict or key.keys()!={"time","value","interpolation","left","right"}:
        raise ValueError("expected complete numeric key")
    mode=key["interpolation"]
    if mode not in MODES:raise ValueError("invalid interpolation")
    at=rational(key["time"])
    data=[at.numerator,at.denominator,number(key["value"]),MODES.index(mode)]
    for side in ("left","right"):
        h=key[side]
        if type(h) is not dict or h.keys()!={"time","value"}:raise ValueError("invalid key tangent")
        t=rational(h["time"])
        if (side=="left" and t.numerator>0) or (side=="right" and t.numerator<0):raise ValueError("invalid tangent direction")
        data.extend((t.numerator,t.denominator,number(h["value"])))
    return RealBufferArgument(tuple(map(float,data)))

def replacement(before,after):
    prior,desired=key_buffer(before),key_buffer(after)
    if prior.values[:2]!=desired.values[:2] or prior==desired:raise ValueError("expected a changed key at the same time")
    return [prior,desired]

def timeline_edit(key,destination):
    if type(key) is dict and key.keys()=={"time","kind","value"}:
        at=rational(key["time"])
        kind,v=key["kind"],key["value"]
        if kind=="int32" and type(v) is int and -2**31<=v<2**31:payload=[v,-1]
        elif kind=="real":payload=[v,-2]
        elif kind=="vector" and type(v) is list and len(v)==3:payload=[v[0],-3,*v[1:]]
        elif kind=="matrix" and type(v) is list and len(v)==12:payload=[v[0],-6,*v[1:]]
        elif kind=="text":
            raw=utf8_bytes(v)
            payload=[len(raw),-7,*raw]
        elif kind=="int64" and type(v) is str and len(v)<=20 and str(int(v))==v and -2**63<=int(v)<2**63:
            n=int(v)%2**64
            payload=[n>>32,-5,n&0xffffffff]
        elif kind=="time":
            t=rational(v)
            payload=[t.numerator,-4,t.denominator]
        else:raise ValueError("unsupported data key")
        if any(type(x) not in (float,int) or not -1.7976931348623157e308<=x<=1.7976931348623157e308 for x in payload):
            raise ValueError("invalid data key")
        before=RealBufferArgument(tuple(map(float,[at.numerator,at.denominator,*payload]+[0]*(0 if kind=="text" else 8-len(payload)))))
    else:before=key_buffer(key)
    if not destination:return [before]
    t=rational(destination[0])
    if Fraction(t.numerator,t.denominator)==Fraction(int(before.values[0]),int(before.values[1])):
        raise ValueError("unchanged key time")
    return [before,t]

def receipt(result,args):
    width=len(args[0].values)
    if len(result)!=1 or type(result[0]) is not RealBufferArgument or len(result[0].values)!=2*width:
        raise RuntimeError("key replacement receipt")
    def unpack(values):
        return decode([RealBufferArgument((1.,0.,1.,0.,0.,0.,*values))],0,1)["keys"][0]
    old,new=result[0].values[:width],result[0].values[width:]
    if old!=args[0].values or old==new:raise RuntimeError("key replacement precondition")
    if type(args[1]) is TimeArgument:
        moved=unpack(new)
        target=args[1]
        if (Fraction(int(new[0]),int(new[1]))!=Fraction(target.numerator,target.denominator)
                or old[2:]!=new[2:]):raise RuntimeError("unexpected retimed key")
        return {"before":unpack(old),"after":moved}
    for i,(wanted,actual) in enumerate(zip(args[1].values,new)):
        if i in (2,6,9):
            if not math.isclose(wanted,actual,abs_tol=1e-7,rel_tol=1e-12):raise RuntimeError("key value mismatch")
        elif wanted!=actual:raise RuntimeError("key structure mismatch")
    return {"before":unpack(old),"after":unpack(new)}
