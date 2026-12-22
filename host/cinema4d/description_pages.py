"""Bounded visible description rows and native cycle entries."""
import math
import re
import struct
from host.cinema4d.native_wire import BULK_LIMIT,IndexBufferArgument,utf8_bytes

LIMIT=65536
PAGE_SIZE=12
INDEX={"type":"integer","minimum":0,"maximum":LIMIT-1}

def schema(path):
    fields={"offset":INDEX,"count":{"type":"integer","minimum":1,"maximum":PAGE_SIZE}}
    return [{"type":"object","properties":fields,"required":["offset","count"],"additionalProperties":False},
            {"type":"object","properties":{**fields,"count":{"type":"integer","minimum":1,"maximum":8},"groups":{"const":True}},"required":["offset","count","groups"],"additionalProperties":False},
            {"type":"object","properties":{**fields,"choices":path,
                "group":{"type":"array","maxItems":8,"items":INDEX}},
             "required":["offset","count","choices"],"additionalProperties":False}]

def valid(selector,path_pattern):
    if type(selector) is not dict:return False
    def index(n):return type(n) is int and 0<=n<LIMIT
    if not index(selector.get("offset")) or type(selector.get("count")) is not int or not 1<=selector["count"]<=PAGE_SIZE:
        return False
    if selector.keys()=={"offset","count"}:return True
    if selector.keys()=={"offset","count","groups"}:return selector['groups'] is True and selector['count']<=8
    path=selector.get("choices")
    group=selector.get("group",[])
    return (not selector.keys()-{"offset","count","choices","group"} and type(path) is str
            and len(path)<=94 and re.fullmatch(path_pattern,path) is not None
            and type(group) is list and len(group)<=8 and all(map(index,group)))

def encode(selector):
    values=[IndexBufferArgument((selector["offset"],selector["count"],*( [1] if selector.get('groups') else selector.get("group",[])))),0]
    if "choices" in selector:values.append(selector["choices"])
    return values

def decode(selector,result,path_pattern):
    cycle="choices" in selector
    if cycle and not result:return None
    if len(result)!=1 or type(result[0]) is not IndexBufferArgument:raise RuntimeError("description page receipt")
    data=result[0].values
    if not 5<=len(data)<=BULK_LIMIT or any(type(x) is not int or not -2**31<=x<2**31 for x in data):
        raise RuntimeError("description page dimensions")
    version,kind,offset,cursor,count=data[:5]
    if (version not in ((1,2,3) if cycle else (2,) if selector.get('groups') else (1,)) or kind!=int(cycle) or offset!=selector["offset"] or not 0<=count<=selector["count"]
            or offset+count>LIMIT or cursor!=-1 and (count!=selector["count"] or cursor!=offset+count or cursor>=LIMIT)):
        raise RuntimeError("description page identity")
    i=5
    def take():
        nonlocal i
        if i>=len(data):raise RuntimeError("truncated description page")
        i+=1
        return data[i-1]
    def text():
        nonlocal i
        size=take()
        if size==-1:return None
        if not 0<=size<=94 or i+size>len(data):raise RuntimeError("description page string length")
        try:
            value=bytes(data[i:i+size]).decode("utf-8")
            utf8_bytes(value)
        except ValueError as exc:raise RuntimeError("invalid description page text") from exc
        i+=size
        return value
    rows=[]
    for index in range(offset,offset+count):
        if cycle:
            ident,tag,label=take(),take(),text()
            if tag not in range(4) or tag in (0,3) and label is not None or tag==2 and label!="" or tag==1 and label=="":
                raise RuntimeError("description choice kind")
            row={"index":index,"id":ident,"kind":("unknown","option","separator","group")[tag],"label":label}
            if version>=2:
                symbol,dtype,flag=text(),take(),take()
                if flag not in range(8 if version==3 else 2) or flag and tag!=0:raise RuntimeError("invalid cycle payload")
                row.update(symbol=symbol,data_type=dtype,integer=take() if flag==1 else None)
                if flag:row["kind"]=("unknown","integer","int64","real","vector","time","matrix","filename")[flag]
                if flag==2:row["value"]=str((take()<<32)+(take()&0xffffffff))
                if flag==7:
                    row["value"]=text()
                    if row["value"] is None:raise RuntimeError("invalid cycle filename")
                elif flag>=3:
                    count={3:1,4:3,5:2,6:12}[flag]
                    numbers=[struct.unpack(">d",struct.pack(">ii",take(),take()))[0] for _ in range(count)]
                    if not all(map(math.isfinite,numbers)):raise RuntimeError("nonfinite cycle payload")
                    if flag==5:
                        if numbers[1]<1 or any(not x.is_integer() or abs(x)>2**53-1 for x in numbers):
                            raise RuntimeError("invalid cycle time")
                        row["value"]=dict(numerator=int(numbers[0]),denominator=int(numbers[1]))
                    else:row["value"]=numbers[0] if flag==3 else numbers
        else:
            path,ident,label=text(),text(),text()
            if not path or not re.fullmatch(path_pattern,path) or ident is not None and not re.fullmatch(r"[a-zA-Z_][a-zA-Z0-9_]{0,87}",ident):
                raise RuntimeError("description page path or identifier")
            row={"index":index,"path":path,"identifier":ident,"label":label}
            if version==2:
                group=text()
                if group is not None and re.fullmatch(path_pattern,group) is None:raise RuntimeError('description group path')
                row['group']=group
        rows.append(row)
    if i!=len(data):raise RuntimeError("unexpected description page tail")
    return {"rows":rows,"next_offset":None if cursor==-1 else cursor}

def output_schema(path):
    def record(**fields):
        return {"type":"object","properties":fields,"required":list(fields),"additionalProperties":False}
    label={"type":["string","null"],"maxLength":94}
    integer={"type":["integer","null"]}
    flag={"type":["boolean","null"]}
    limit={"oneOf":[{"type":["number","null"]},{"type":"array","minItems":3,"maxItems":3,"items":{"type":"number"}}]}
    detail=record(path=path,dtype={"type":"integer"},enabled={"type":"boolean"},unit=integer,
                  animation=integer,editable=flag,minimum_exclusive=flag,maximum_exclusive=flag,
                  minimum=limit,maximum=limit,step=limit,
                  cycle_ids={"type":["array","null"],"items":{"type":"integer"},"uniqueItems":True,"maxItems":BULK_LIMIT})
    detail["properties"].update(slider_minimum=limit,slider_maximum=limit,default=limit)
    entry=record(index=INDEX,path=path,identifier=label,label=label)
    grouped=record(index=INDEX,path=path,identifier=label,label=label,group={"oneOf":[path,{"type":"null"}]})
    choice=record(index=INDEX,id={"type":"integer"},kind={"enum":["unknown","option","separator","group"]},label=label)
    extended=record(index=INDEX,id={"type":"integer"},kind={"enum":["unknown","option","separator","group","integer"]},
                    label=label,symbol=label,data_type={"type":"integer"},integer={"type":["integer","null"]})
    payloads=[record(index=INDEX,id={"type":"integer"},kind={"const":kind},label={"type":"null"},
                     symbol=label,data_type={"type":"integer"},integer={"type":"null"},value=schema)
              for kind,schema in (("filename",{"type":"string","maxLength":94}),("int64",{"type":"string"}),("real",{"type":"number"}),
                  ("vector",{"type":"array","items":{"type":"number"},"minItems":3,"maxItems":3}),
                  ("matrix",{"type":"array","items":{"type":"number"},"minItems":12,"maxItems":12}),
                  ("time",record(numerator={"type":"integer"},denominator={"type":"integer","minimum":1})))]
    page=record(rows={"type":"array","items":{"oneOf":[entry,grouped,choice,extended,*payloads]},"maxItems":PAGE_SIZE},
                next_offset={"oneOf":[INDEX,{"type":"null"}]})
    return {"oneOf":[{"type":"null"},record(path=path,label={"type":"string"}),
                     record(path=path,identifier=label),detail,page]}
