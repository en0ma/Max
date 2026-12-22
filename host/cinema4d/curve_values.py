"""Typed numeric curve snapshots and exact key times on the existing track lease."""
from fractions import Fraction
import math
from host.cinema4d.native_wire import TimeArgument,RealBufferArgument,valid_time,utf8_bytes

MODES=("SPLINE","LINEAR","STEP")
MAX_KEYS=4096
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
        ("container",record(id={"type":"integer"},entries={"type":"array","maxItems":256,
            "items":record(id={"type":"integer"},kind={"enum":["int32","int64","real","vector","matrix","filename","text","time","link","container"]},value={})})),
        ("pla",record(points={"type":"array","items":{"type":"number"},"minItems":3,"maxItems":1048572},
                      handles={"type":"array","items":{"type":"number"},"maxItems":699048})),
        ("link",{"type":"string","pattern":"^[a-f0-9]{32}:e[1-9][0-9]{0,3}$"}),
        ("filename",{"type":"string","maxLength":94}),("text",{"type":"string","maxLength":94}))]}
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

def decode(result,offset,size,namespace=None,depth=0):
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
        width=15 if mode==-6 else 4+integer(v) if mode in (-11,-7,-10) else 10
        if mode==-9:
            if i+5>len(data):raise RuntimeError("short PLA key")
            points,tangents=integer(v),integer(data[i+4])
            width=5+3*points+6*tangents
            if points<1 or tangents not in (0,points) or width>4090:raise RuntimeError("PLA shape")
        if width<4 or i+width>len(data):raise RuntimeError("curve record width")
        fields=data[i+4:i+width]
        i+=width
        at=time(n,d)
        current=Fraction(at["numerator"],at["denominator"])
        if previous is not None and current<=previous:raise RuntimeError("key order")
        previous=current
        if mode==-10:
            if depth>=3 or not fields or width>2048:raise RuntimeError("container dimensions")
            def identifier(x):
                n=integer(x)
                if not -2**31<=n<2**31:raise RuntimeError("container identifier")
                return n
            entries=[]
            cursor=1
            while cursor<len(fields):
                if len(entries)>=256 or cursor+4>len(fields):raise RuntimeError("short container entry")
                ident,length=identifier(fields[cursor]),integer(fields[cursor+1])
                cursor+=2
                if ident==-1 or length<2 or cursor+length>len(fields):raise RuntimeError("container entry length")
                code,first=fields[cursor:cursor+2]
                if code not in (-11,-10,-8,-7,-6,-5,-4,-3,-2,-1):raise RuntimeError("container entry kind")
                if code not in (-11,-10,-7,-6) and length!=4:raise RuntimeError("container scalar width")
                padding=() if code in (-11,-10,-7,-6) else (0.,)*4
                item=RealBufferArgument((1.,0.,1.,0.,0.,0.,0.,1.,first,code,*fields[cursor+2:cursor+length],*padding))
                child=decode([item],0,1,namespace,depth+1)["keys"][0]
                entries.append(dict(id=ident,kind=child["kind"],value=child["value"]))
                cursor+=length
            keys.append(dict(time=at,kind="container",value=dict(id=identifier(fields[0]),entries=entries)))
            continue
        if mode==-9:
            keys.append(dict(time=at,kind="pla",value=dict(points=list(fields[1:1+3*points]),handles=list(fields[1+3*points:]))))
            continue
        if mode==-8:
            if not namespace or not 1<=integer(v)<=9999 or any(fields):raise RuntimeError("invalid link key")
            keys.append(dict(time=at,kind="link",value=namespace+":e"+str(int(v))))
            continue
        if mode in (-11,-7):
            try:
                if any(not 0<=x<=255 for x in fields):raise ValueError("byte")
                text=bytes(integer(x) for x in fields).decode("utf-8")
                utf8_bytes(text)
            except ValueError as exc:raise RuntimeError("invalid text key") from exc
            keys.append(dict(time=at,kind="filename" if mode==-11 else "text",value=text))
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

def timeline_edit(key,destination,namespace=None,depth=0):
    if type(key) is dict and key.keys()=={"time","kind","value"}:
        at=rational(key["time"])
        kind,v=key["kind"],key["value"]
        if kind=="int32" and type(v) is int and -2**31<=v<2**31:payload=[v,-1]
        elif kind=="container" and type(v) is dict and v.keys()=={"id","entries"}:
            def valid_id(n):return type(n) is int and -2**31<=n<2**31
            if depth>=3 or not valid_id(v["id"]) or type(v["entries"]) is not list or len(v["entries"])>256:
                raise ValueError("container dimensions")
            payload=[0,-10,v["id"]]
            for entry in v["entries"]:
                if (type(entry) is not dict or entry.keys()!={"id","kind","value"} or not valid_id(entry["id"])
                        or entry["id"]==-1 or entry["kind"]=="pla"):raise ValueError("container entry")
                child=dict(time=key["time"],kind=entry["kind"],value=entry["value"])
                values=timeline_edit(child,[],namespace,depth+1)[0].values[2:]
                if values[1] not in (-11,-10,-7,-6):values=values[:4]
                payload.extend([entry["id"],len(values),values[1],values[0],*values[2:]])
                if len(payload)>2046:raise ValueError("container too large")
            payload[0]=len(payload)-2
        elif kind=="pla" and type(v) is dict and v.keys()=={"points","handles"}:
            xyz,handles=v["points"],v["handles"]
            if (type(xyz) is not list or type(handles) is not list or not xyz or len(xyz)%3
                    or len(handles) not in (0,2*len(xyz)) or 5+len(xyz)+len(handles)>1048578):raise ValueError("PLA shape")
            payload=[len(xyz)//3,-9,len(handles)//6,*xyz,*handles]
        elif kind=="link" and namespace and type(v) is str and v.startswith(namespace+":e"):
            token=v[len(namespace)+2:]
            if not 1<=len(token)<=4 or not token.isascii() or not token.isdigit() or token.startswith("0"):
                raise ValueError("invalid link key")
            payload=[int(token),-8]
        elif kind=="real":payload=[v,-2]
        elif kind=="vector" and type(v) is list and len(v)==3:payload=[v[0],-3,*v[1:]]
        elif kind=="matrix" and type(v) is list and len(v)==12:payload=[v[0],-6,*v[1:]]
        elif kind in ("text","filename"):
            raw=utf8_bytes(v)
            payload=[len(raw),-11 if kind=="filename" else -7,*raw]
        elif kind=="int64" and type(v) is str and len(v)<=20 and str(int(v))==v and -2**63<=int(v)<2**63:
            n=int(v)%2**64
            payload=[n>>32,-5,n&0xffffffff]
        elif kind=="time":
            t=rational(v)
            payload=[t.numerator,-4,t.denominator]
        else:raise ValueError("unsupported data key")
        if any(type(x) not in (float,int) or not -1.7976931348623157e308<=x<=1.7976931348623157e308 for x in payload):
            raise ValueError("invalid data key")
        before=RealBufferArgument(tuple(map(float,[at.numerator,at.denominator,*payload]+[0]*(0 if kind in ("filename","text","pla","container") else 8-len(payload)))))
    else:before=key_buffer(key)
    if not destination:return [before]
    t=rational(destination[0])
    if Fraction(t.numerator,t.denominator)==Fraction(int(before.values[0]),int(before.values[1])):
        raise ValueError("unchanged key time")
    return [before,t]

def receipt(result,args,namespace=None):
    width=len(args[0].values)
    if width>4090:
        v=args[0].values
        if (v[3]!=-9 or len(result)!=1 or type(result[0]) is not RealBufferArgument or len(result[0].values)!=5
                or any(type(x) is not float or not math.isfinite(x) or not x.is_integer() for x in result[0].values)):
            raise RuntimeError("staged key receipt")
        n,d,nn,dd,size=map(int,result[0].values)
        if ((n,d)!=v[:2] or size!=width or not valid_time(TimeArgument(nn,dd)) or
                Fraction(nn,dd)!=Fraction(args[1].numerator,args[1].denominator)):
            raise RuntimeError("staged key mismatch")
        split=5+int(v[2])*3
        def key(a,b):
            return dict(time=dict(numerator=a,denominator=b),kind="pla",value=dict(points=list(v[5:split]),handles=list(v[split:])))
        return dict(before=key(n,d),after=key(nn,dd))
    compact=width>2048 and type(args[1]) is TimeArgument and args[0].values[3]==-9
    if len(result)!=1 or type(result[0]) is not RealBufferArgument or len(result[0].values)!=(width+2 if compact else 2*width):
        raise RuntimeError("key replacement receipt")
    def unpack(values):
        return decode([RealBufferArgument((1.,0.,1.,0.,0.,0.,*values))],0,1,namespace)["keys"][0]
    old,new=result[0].values[:width],result[0].values[width:]
    if compact:new=(*new,*old[2:])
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

def snapshot_page(result,offset,size,pla):
    if not result and not pla:return None
    if len(result)!=1 or type(result[0]) is not RealBufferArgument:raise RuntimeError("snapshot receipt")
    data=result[0].values
    if len(data)<5 or len(data)>4096 or any(type(x) is not float or not math.isfinite(x) for x in data):
        raise RuntimeError("snapshot values")
    n,d,total,start,paired=data[:5]
    if (not total.is_integer() or not offset<=total<=2147483647 or start!=offset or paired not in (0,1)
            or not pla and paired):raise RuntimeError("snapshot header")
    count=min(size,int(total)-offset)
    if len(data)!=5+count*(9 if paired else 3):raise RuntimeError("snapshot length")
    page=dict(count=int(total),offset=offset,points=list(data[5:5+3*count]))
    if pla:
        if not n.is_integer() or not d.is_integer() or abs(n)>2**53-1 or not 1<=d<=2**53-1:raise RuntimeError("snapshot time")
        page.update(time=dict(numerator=int(n),denominator=int(d)),handles=list(data[5+3*count:]))
    else:
        if not n.is_integer() or not d.is_integer() or not 0<=n<=240 or not 1<=d<=240:raise RuntimeError("cache time")
        page.update(frame=int(n),fps=int(d))
    return page

def face_page(result,offset,size):
    from host.cinema4d.native_wire import IndexBufferArgument
    if not result:return None
    if len(result)!=1 or type(result[0]) is not IndexBufferArgument:raise RuntimeError("cache polygon receipt")
    data=result[0].values
    if len(data)<5 or any(type(x) is not int or not 0<=x<2**31 for x in data):raise RuntimeError("cache polygon values")
    frame,fps,total,start,points=data[:5]
    if (frame>240 or not 1<=fps<=240 or start!=offset or total<offset
            or len(data)!=5+4*min(size,total-offset) or any(x>=points for x in data[5:])):
        raise RuntimeError("cache polygon bounds")
    return dict(frame=frame,fps=fps,count=total,offset=start,point_count=points,faces=list(data[5:]))

def cache_transform_page(result,offset,size):
    from host.cinema4d.native_wire import IndexBufferArgument
    if not result:return None
    if len(result)!=1 or type(result[0]) is not RealBufferArgument:raise RuntimeError("cache transform receipt")
    raw=result[0].values
    if len(raw)<4 or any(type(x) is not float or not -1e12<=x<=1e12 for x in raw):
        raise RuntimeError("cache transform values")
    if not raw[2].is_integer() or not 1<=raw[2]<=1024 or offset>raw[2]:
        raise RuntimeError("cache transform count")
    length=min(size,int(raw[2])-offset)
    end=4+5*length
    if len(raw)!=end+12*length or any(not x.is_integer() for x in raw[:end]):
        raise RuntimeError("cache transform width")
    page=cache_tree_page([IndexBufferArgument(tuple(map(int,raw[:end])))],offset,size)
    nodes=page.pop("nodes")
    for i,node in enumerate(nodes):
        node["local_matrix"]=list(raw[end+12*i:end+12*(i+1)])
    return dict(page,transforms=nodes)


def cache_tree_page(result,offset,size):
    from host.cinema4d.native_wire import IndexBufferArgument
    if not result:return None
    if len(result)!=1 or type(result[0]) is not IndexBufferArgument:raise RuntimeError("cache tree receipt")
    data=result[0].values
    if len(data)<4 or any(type(x) is not int for x in data):raise RuntimeError("cache tree values")
    frame,fps,total,start=data[:4]
    if not 0<=frame<=240 or not 1<=fps<=240 or not offset==start<=total<=1024 or len(data)!=4+5*min(size,total-offset):
        raise RuntimeError("cache tree header")
    nodes=[]
    for i in range((len(data)-4)//5):
        parent,sibling,kind,points,faces=data[4+5*i:9+5*i]
        index=offset+i
        if (not -1<=parent<index or (parent==-1)!=(index==0) or not 0<=sibling<=255 or (index==0 and sibling) or
            not 1<=kind<2**31 or not -1<=points<2**31 or not -1<=faces<2**31 or (faces>=0 and points<0)):
            raise RuntimeError("cache node identity")
        nodes.append(dict(index=index,parent=None if parent==-1 else parent,sibling=sibling,type=kind,
                          point_count=None if points==-1 else points,face_count=None if faces==-1 else faces))
    return dict(frame=frame,fps=fps,count=total,offset=offset,nodes=nodes)
