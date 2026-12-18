"""Decode the bounded GetDescription projection without guessing missing fields."""
import math
from host.cinema4d.native_wire import BULK_LIMIT,RealBufferArgument

def decode_metadata(path,result):
    if not result:return None
    if len(result)!=1 or type(result[0]) is not RealBufferArgument:
        raise RuntimeError("property metadata receipt")
    values=result[0].values
    if not 12<=len(values)<=BULK_LIMIT or any(type(x) is not float or not math.isfinite(x) for x in values):
        raise RuntimeError("property metadata dimensions")
    def integer(v):
        if not v.is_integer() or not -(2**31)<=v<2**31:raise RuntimeError("property metadata integer")
        return int(v)
    def flag(v):
        if v not in (0.,1.):raise RuntimeError("property metadata flag")
        return bool(v)
    version,dtype,enabled=values[:3]
    if version not in (1,2) or integer(dtype)!=int(path.split("/")[-1].split(":")[1]):
        raise RuntimeError("property metadata identity")
    row={"path":path,"dtype":int(dtype),"enabled":flag(enabled)}
    i=3
    fields=("unit","animation","editable","minimum_exclusive","maximum_exclusive","minimum","maximum","step")
    if version==2:fields+=("slider_minimum","slider_maximum","default")
    for field in fields:
        if i>=len(values):raise RuntimeError("missing property metadata")
        width=integer(values[i])
        i+=1
        if width not in (0,1,3) or i+width>=len(values):raise RuntimeError("property metadata width")
        if width==0:row[field]=None
        elif width==3:
            if field not in ("minimum","maximum","step","slider_minimum","slider_maximum","default"):raise RuntimeError("unexpected vector metadata")
            row[field]=list(values[i:i+3])
        elif field in ("unit","animation"):row[field]=integer(values[i])
        elif field in ("editable","minimum_exclusive","maximum_exclusive"):row[field]=flag(values[i])
        else:row[field]=values[i]
        i+=width
    count=integer(values[i])
    if count< -1 or len(values)!=i+1+max(0,count):raise RuntimeError("property cycle size")
    choices=[integer(v) for v in values[i+1:]]
    if len(set(choices))!=len(choices):raise RuntimeError("ambiguous property cycle")
    row["cycle_ids"]=choices if count>=0 else None
    return row
