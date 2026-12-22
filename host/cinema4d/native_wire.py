"""Bounded typed OB03 reader transport for a trusted native owner embedding."""
import math
import re
import struct
from dataclasses import dataclass
from threading import get_ident

ID=re.compile(r"ob:[0-9a-f]{32}")
RESOURCE=re.compile(r"[a-f0-9]{32}:[1-9][0-9]{0,9}")
HEADER=struct.Struct("<4sI16sIB3x")
RESULT_HEADER=struct.Struct("<4sI16sIBB2x")
MAX_ARGS=6
SMALL_REQUEST=32+25*MAX_ARGS
SMALL_RESPONSE=32+96
BULK_LIMIT=4096
MAX_REQUEST=65536
MAX_RESPONSE=32+4+8*BULK_LIMIT
MAX_TEXT=94

@dataclass(frozen=True)
class RealBufferArgument:
    values:tuple

@dataclass(frozen=True)
class IndexBufferArgument:
    values:tuple

def buffer_payload(value):
    values=value.values
    if type(values) is not tuple or len(values)>BULK_LIMIT:raise ValueError("native buffer count")
    if type(value) is RealBufferArgument:
        if not all(floating(v) for v in values):raise ValueError("native real buffer value")
        return 14,struct.pack("<I",len(values))+struct.pack("<"+"d"*len(values),*values)
    if not all(type(v) is int and -(2**31)<=v<2**31 for v in values):raise ValueError("native index buffer value")
    return 15,struct.pack("<I",len(values))+struct.pack("<"+"i"*len(values),*values)

@dataclass(frozen=True)
class ResourceArgument:
    id:int

@dataclass(frozen=True)
class Int64Argument:
    value:int

@dataclass(frozen=True)
class TimeArgument:
    numerator:int
    denominator:int

def valid_time(value):
    return (type(value) is TimeArgument and type(value.numerator) is int and
            type(value.denominator) is int and abs(value.numerator)<=2**53-1 and
            1<=value.denominator<=2**53-1)

@dataclass(frozen=True)
class Utf8Argument:
    value:str

def utf8_bytes(value):
    if type(value) is not str or any(ord(ch)<32 or 127<=ord(ch)<=159 for ch in value):
        raise ValueError("invalid authored text")
    try:raw=value.encode("utf-8")
    except UnicodeError as exc:raise ValueError("invalid authored text") from exc
    if len(raw)>MAX_TEXT:raise ValueError("authored text byte budget")
    return raw

@dataclass(frozen=True)
class FlaggedLinksArgument:
    flag_count:int
    default_flags:int
    items:tuple

def valid_flagged_links(v):
    return (type(v) is FlaggedLinksArgument and type(v.flag_count) is int and 0<=v.flag_count<=32 and
        type(v.default_flags) is int and -(2**31)<=v.default_flags<2**31 and
        type(v.items) is tuple and len(v.items)<=8 and
        all(type(item) is tuple and len(item)==2 and uint32(item[0]) and
            type(item[1]) is int and -(2**31)<=item[1]<2**31 for item in v.items) and
        len({item[0] for item in v.items})==len(v.items))

@dataclass(frozen=True)
class ResourceArrayArgument:
    ids:tuple

def text_bytes(value):
    if type(value) is not str or len(value)>MAX_TEXT or any(not 32<=ord(c)<=126 for c in value):raise ValueError("invalid native text")
    return value.encode("ascii")

def uint32(v):
    return type(v) is int and 1<=v<=0xffffffff

def floating(v):
    return type(v) in (int,float) and abs(v)<=1.7976931348623157e308 and math.isfinite(v)

def encode_request(sequence,signature,receiver,arguments):
    if not uint32(sequence) or not uint32(receiver) or type(signature) is not str or not ID.fullmatch(signature):
        raise ValueError("invalid typed request identity")
    if type(arguments) not in (tuple,list) or len(arguments)>MAX_ARGS:raise ValueError("typed argument limit")
    parts=[HEADER.pack(b"OB03",sequence,bytes.fromhex(signature[3:]),receiver,len(arguments))]
    bulk_bytes=0
    for value in arguments:
        if type(value) in (RealBufferArgument,IndexBufferArgument):
            tag,payload=buffer_payload(value);parts.append(bytes([tag])+payload);bulk_bytes+=len(payload)+1
        elif type(value) is bool:parts.append(struct.pack("<BB",5,int(value)))
        elif type(value) is ResourceArgument and uint32(value.id):parts.append(struct.pack("<BI",6,value.id))
        elif type(value) is Int64Argument and type(value.value) is int and -(2**63)<=value.value<2**63:
            parts.append(struct.pack("<Bq",9,value.value))
        elif valid_time(value):
            parts.append(struct.pack("<B2d",11,value.numerator,value.denominator))
        elif valid_flagged_links(value):
            parts.append(struct.pack("<BBii",13,len(value.items),value.flag_count,value.default_flags)+
                b"".join(struct.pack("<Ii",ident,flags) for ident,flags in value.items))
        elif type(value) is ResourceArrayArgument and type(value.ids) is tuple and len(value.ids)<=16 and all(uint32(i) for i in value.ids):
            parts.append(struct.pack("<BB"+"I"*len(value.ids),10,len(value.ids),*value.ids))
        elif type(value) is Utf8Argument:
            text=utf8_bytes(value.value);parts.append(struct.pack("<BH",12,len(text))+text)
        elif type(value) is str:
            text=text_bytes(value);parts.append(struct.pack("<BH",7,len(text))+text)
        elif value is None:parts.append(b"\x08")
        elif type(value) is int and -(2**31)<=value<2**31:parts.append(struct.pack("<Bi",1,value))
        elif type(value) is float and floating(value):parts.append(struct.pack("<Bd",2,value))
        elif type(value) in (list,tuple) and len(value)==3 and all(floating(v) for v in value):
            parts.append(struct.pack("<B3d",3,*value))
        elif type(value) in (list,tuple) and len(value)==12 and all(floating(v) for v in value):
            parts.append(struct.pack("<B12d",4,*value))
        else:raise ValueError("unsupported typed argument")
    raw=b"".join(parts)
    if len(raw)>MAX_REQUEST or len(raw)-bulk_bytes>SMALL_REQUEST:raise ValueError("typed request byte budget")
    return raw

def decode_result(request,response):
    if type(request) is not bytes or not 32<=len(request)<=MAX_REQUEST or request[:4]!=b"OB03":
        raise ValueError("invalid typed request")
    if type(response) is not bytes or not 32<=len(response)<=MAX_RESPONSE:
        raise ValueError("typed result size")
    magic,seq,ident,receiver,status,tag=RESULT_HEADER.unpack_from(response)
    _,expected_seq,expected_id,expected_receiver,_=HEADER.unpack_from(request)
    if (magic!=b"OR03" or (seq,ident,receiver)!=(expected_seq,expected_id,expected_receiver)
        or response[30:32]!=b"\0\0" or status>4):
        raise ValueError("typed result correlation")
    if status:
        if tag or len(response)!=32:raise ValueError("invalid typed rejection")
        raise RuntimeError("native typed call rejected: "+str(status))
    payload=response[32:]
    if len(response)>SMALL_RESPONSE and tag not in (14,15):raise ValueError("native small result budget")
    if tag in (14,15):
        if len(payload)<4:raise ValueError("native buffer header")
        count=struct.unpack_from("<I",payload)[0];stride=8 if tag==14 else 4
        if count>BULK_LIMIT or len(payload)!=4+stride*count:raise ValueError("native buffer size")
        values=struct.unpack_from("<"+("d" if tag==14 else "i")*count,payload,4)
        value=RealBufferArgument(values) if tag==14 else IndexBufferArgument(values)
        buffer_payload(value)
        return [value]
    if tag==5:
        if payload not in (b"\0",b"\1"):raise ValueError("invalid native Boolean")
        return [payload==b"\1"]
    if tag==6:
        if len(payload)!=4:raise ValueError("invalid native resource result")
        return [ResourceArgument(struct.unpack("<I",payload)[0])]
    if tag==7:
        if len(payload)<2 or struct.unpack_from("<H",payload)[0]!=len(payload)-2:raise ValueError("invalid native text size")
        value=payload[2:].decode("ascii")
        text_bytes(value)
        return [value]
    if tag==12:
        if len(payload)<2 or struct.unpack_from("<H",payload)[0]!=len(payload)-2:raise ValueError("invalid native authored text size")
        try:value=payload[2:].decode("utf-8")
        except UnicodeError as exc:raise ValueError("invalid native authored text") from exc
        utf8_bytes(value)
        return [Utf8Argument(value)]
    if tag==9:
        if len(payload)!=8:raise ValueError("invalid native Int64")
        return [Int64Argument(struct.unpack("<q",payload)[0])]
    if tag==11:
        if len(payload)!=16:raise ValueError("invalid native BaseTime")
        n,d=struct.unpack("<2d",payload)
        if not all(math.isfinite(x) and x.is_integer() for x in (n,d)):raise ValueError("invalid native BaseTime fraction")
        value=TimeArgument(int(n),int(d))
        if not valid_time(value):raise ValueError("invalid native BaseTime bounds")
        return [value]
    if tag==13:
        if len(payload)<9 or payload[0]>8 or len(payload)!=9+8*payload[0]:raise ValueError("invalid flagged link result")
        _,count,default=struct.unpack_from("<Bii",payload)
        value=FlaggedLinksArgument(count,default,tuple(struct.iter_unpack("<Ii",payload[9:])))
        if not valid_flagged_links(value):raise ValueError("invalid flagged link metadata")
        return [value]
    if tag==10:
        if not payload or payload[0]>16 or len(payload)!=1+4*payload[0]:raise ValueError("invalid native resource array")
        ids=struct.unpack_from("<"+"I"*payload[0],payload,1)
        if not all(uint32(i) for i in ids):raise ValueError("null resource array member")
        return [ResourceArrayArgument(ids)]
    if tag==8:
        if payload:raise ValueError("invalid native void result")
        return []
    fmt={1:"<i",2:"<d",3:"<3d",4:"<12d"}.get(tag)
    if fmt is None or len(response)!=32+struct.calcsize(fmt):raise ValueError("invalid typed result codec")
    values=struct.unpack_from(fmt,response,32)
    if any(type(v) is float and not math.isfinite(v) for v in values):raise ValueError("nonfinite typed result")
    return list(values)

class WireReadBackend:
    """Connect the admission compiler to an authenticated, owner-bound exchange.

    Typed argument kinds are supplied by the admitted binding descriptor, not
    by a remote caller. The local guard must verify membership and contextual
    constraints. The exchange must independently enforce owner-side policy.
    """
    def __init__(self,namespace,bindings,guard,exchange,*,start_sequence=0):
        if not re.fullmatch(r"[a-f0-9]{32}",namespace) or not callable(guard) or not callable(exchange):
            raise ValueError("invalid typed backend")
        if type(start_sequence) is not int or not 0<=start_sequence<0xffffffff:raise ValueError("invalid typed start sequence")
        self.namespace=namespace;self.owner=get_ident();self.sequence=start_sequence
        self.bindings={row["id"]:tuple(row["arguments"]) for row in bindings}
        if len(self.bindings)!=len(bindings):raise ValueError("duplicate typed route")
        self.guard=guard;self.exchange=exchange;self.failed=False
    def validate(self,kind,resource,signature,args):
        if get_ident()!=self.owner or self.failed:return False
        if (signature not in self.bindings or type(resource) is not str or not RESOURCE.fullmatch(resource)
            or not resource.startswith(self.namespace+":") or not uint32(int(resource.split(":")[1]))
            or len(args)!=len(self.bindings[signature])):return False
        return self.guard(kind,resource,signature,args) is True
    def read(self,signature,resource,args):
        if get_ident()!=self.owner or self.failed:raise RuntimeError("typed backend unavailable")
        if type(resource) is not str or not RESOURCE.fullmatch(resource) or not resource.startswith(self.namespace+":"):
            raise ValueError("foreign native resource")
        kinds=self.bindings[signature]
        if len(kinds)!=len(args):raise ValueError("typed argument arity")
        converted=[]
        for kind,value in zip(kinds,args):
            if kind=="std::int32_t" and type(value) is int and -(2**31)<=value<2**31:converted.append(value)
            elif kind=="double" and floating(value):converted.append(float(value))
            elif kind=="float":
                from capability_registry.native_admission import exact_float32
                if not exact_float32(value):raise ValueError("inexact Float32 argument")
                converted.append(float(value))
            elif kind=="bool" and type(value) is bool:converted.append(value)
            elif kind=="omni::native_call::Int64Value" and type(value) is str and re.fullmatch(r"(?:0|-?[1-9][0-9]{0,18})",value) and -(2**63)<=int(value)<2**63:converted.append(Int64Argument(int(value)))
            elif kind in ("omni::native_call::VectorValue","omni::native_call::MatrixValue") and type(value) is list and len(value)==(3 if kind.endswith("VectorValue") else 12) and all(floating(v) for v in value):
                converted.append([float(v) for v in value])
            else:raise ValueError("invalid native argument codec")
        self.sequence+=1
        request=encode_request(self.sequence,signature,int(resource.split(":")[1]),converted)
        try:return [str(v.value) if type(v) is Int64Argument else v for v in decode_result(request,self.exchange(request))]
        except Exception:
            self.failed=True
            raise
    def write(self,signature,resource,args):
        # The admitted owner policy, not the wire codec, chooses the effect.
        return self.read(signature,resource,args)


def managed_request(raw,rpc):
    """Upgrade reviewed object value reads and vector mutations to OB03.

    Preserve public managed units, bounds and sequence. Unsupported contextual
    receivers, borrowed references and other operations retain OB01/OB02.
    """
    _,seq,op,receiver,x,y,z,index,reserved=rpc["REQ"].unpack(raw)
    rpc["scene_validate"](raw,seq)
    row=rpc["_SCENE_ROWS"][op]
    if row.get("execution_strategy")!="generated_cpp" or not receiver:
        return rpc["native_signature_request"](raw)
    if row["effect"]=="write" and "native_setter_signature" in row:
        _,codec=rpc["_vector_codec"](row)
        if index or reserved:raise ValueError("invalid typed mutation fields")
        return encode_request(seq,row["id"],receiver,[[(n-codec["bias"])/codec["factor"] for n in (x,y,z)]])
    if row["effect"]!="read" or y or z or index or reserved or "native_resource_read" in row:
        return rpc["native_signature_request"](raw)
    numeric=row.get("native_numeric_read")
    if numeric is not None and numeric["receiver"]=="container":
        return encode_request(seq,row["id"],receiver,[x])
    if x or (numeric is not None and numeric["receiver"]!="object"):
        return rpc["native_signature_request"](raw)
    return encode_request(seq,row["id"],receiver,[])

def managed_response(raw,native,response,rpc):
    """Translate verified OB03 receipts to the existing broker result contract."""
    if native[:4]!=b"OB03":return response
    _,seq,op,receiver,*_=rpc["REQ"].unpack(raw)
    if native!=managed_request(raw,rpc):raise ValueError("managed typed request mismatch")
    if len(response)>=32 and response[28] in (2,3):
        try:decode_result(native,response)
        except RuntimeError:
            return rpc["RES"].pack(rpc["MAGIC"],seq,4 if response[28]==2 else 3,0,0,0)
        raise ValueError("invalid typed rejection")
    values=decode_result(native,response)
    row=rpc["_SCENE_ROWS"][op]
    numeric=row.get("native_numeric_read")
    if numeric is not None:
        expected_type=int if numeric["wire"]=="i32" else float
        if len(values)!=numeric["count"] or any(type(v) is not expected_type for v in values):
            raise ValueError("managed numeric type mismatch")
        result=rpc["RES"].pack(rpc["MAGIC"],seq,0,len(values),0,0)+struct.pack("<"+"d"*len(values),*values)
    elif "native_scalar_read" in row:
        if len(values)!=1 or type(values[0]) is not int or values[0]<0:raise ValueError("managed integer type mismatch")
        result=rpc["RES"].pack(rpc["MAGIC"],seq,0,values[0],0,0)
    else:
        _,codec=rpc["_vector_codec"](row)
        if len(values)!=3 or any(type(v) is not float for v in values):raise ValueError("managed vector type mismatch")
        scaled=[v*codec["factor"]+codec["bias"] for v in values]
        rounded=[round(v) for v in scaled]
        if any(abs(v-r)>1e-4 or not 0<=r<=0xffffffff for v,r in zip(scaled,rounded)):
            raise ValueError("managed vector quantization mismatch")
        result=rpc["RES"].pack(rpc["MAGIC"],seq,0,*rounded)
    rpc["scene_response"](raw,result)
    return result
