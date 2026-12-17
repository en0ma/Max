"""Typed numeric curve snapshots and exact key times on the existing track lease."""
from fractions import Fraction
import math
from host.cinema4d.native_wire import TimeArgument,RealBufferArgument,valid_time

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
            or len(data)!=6+10*min(size,count-start)):raise RuntimeError("curve shape")
    keys=[]
    previous=None
    for i in range(6,len(data),10):
        n,d,v,mode,ln,ld,lv,rn,rd,rv=data[i:i+10]
        at=time(n,d)
        current=Fraction(at["numerator"],at["denominator"])
        if integer(mode) not in range(len(MODES)) or previous is not None and current<=previous:
            raise RuntimeError("curve order or interpolation")
        keys.append(dict(time=at,value=v,interpolation=MODES[int(mode)],left=dict(time=time(ln,ld),value=lv),
                         right=dict(time=time(rn,rd),value=rv)))
        previous=current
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
    before=key_buffer(key)
    if not destination:return [before]
    t=rational(destination[0])
    if Fraction(t.numerator,t.denominator)==Fraction(int(before.values[0]),int(before.values[1])):
        raise ValueError("unchanged key time")
    return [before,t]

def receipt(result,args):
    if len(result)!=1 or type(result[0]) is not RealBufferArgument or len(result[0].values)!=20:
        raise RuntimeError("key replacement receipt")
    def unpack(values):
        return decode([RealBufferArgument((1.,0.,1.,0.,0.,0.,*values))],0,1)["keys"][0]
    old,new=result[0].values[:10],result[0].values[10:]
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
