"""Correlated, bounded native registry observations. Never installs a route."""
import re
MAX_BYTES=16*1024*1024
LIMIT=16384

def number(value,maximum=LIMIT):
    if not re.fullmatch(r"0|[1-9][0-9]{0,9}",value) or int(value)>maximum:
        raise ValueError("invalid runtime inventory count")
    return int(value)

def text(token):
    if token=="-":return ""
    if not re.fullmatch(r"(?:[0-9a-f]{2}){1,256}",token):raise ValueError("invalid runtime inventory text")
    result=bytes.fromhex(token).decode("utf-8")
    if any(ord(ch)<32 and ch not in "\t\r\n" for ch in result):raise ValueError("invalid runtime inventory control")
    return result

def parse(raw,nonce,version):
    if type(raw) is not bytes or not 0<len(raw)<=MAX_BYTES:raise ValueError("runtime inventory byte budget")
    lines=raw.decode("ascii").splitlines()
    if len(lines)<6 or len(lines)>LIMIT+6 or lines[0]!="OBI1 "+nonce+" "+version or lines[-1]!="END":
        raise ValueError("runtime inventory correlation")
    rows={}
    for line in lines[1:-5]:
        fields=line.split(" ")
        if len(fields)!=4 or fields[0]!="C":raise ValueError("invalid command observation")
        ident=number(fields[1],2**31-1)
        name=text(fields[2]);help_text=text(fields[3])
        if not ident or not name:raise ValueError("invalid registered command")
        key="observed:classic-command:"+str(ident)
        if key in rows:raise ValueError("duplicate registered command")
        rows[key]={"id":key,"name":name,"description":help_text,"command_id":ident,
            "native_symbols":["CallCommand","FindPlugin"],"execution_strategy":"classic_command",
            "evidence":"runtime_registered_command","runtime_enabled":False,"invocable":False,
            "next_gate":"documented_public_headless_context_and_independent_verification"}
    p,r,i,m=(line.split(" ") for line in lines[-5:-1])
    if len(p)!=6 or p[0]!="P" or len(r)!=9 or r[0]!="R" or len(i)!=2 or i[0]!="I" or len(m)!=3 or m[0]!="M":
        raise ValueError("invalid runtime inventory summary")
    plugins,commands,unnamed,duplicates=(number(v) for v in p[1:5])
    if commands!=len(rows)+unnamed or commands+duplicates>plugins:raise ValueError("inconsistent command counts")
    visited=number(r[1]);kinds=[number(v) for v in r[3:]]
    if sum(kinds)!=visited:raise ValueError("inconsistent reflection counts")
    purity=number(i[1],2)
    modern=None if m[1]=="-1" else number(m[1])
    for flag in (p[5],r[2],m[2]):
        if flag not in ("0","1"):raise ValueError("invalid inventory completeness")
    if modern is None and m[2]!="0":raise ValueError("invalid unavailable modern registry")
    return {"rows":rows,"summary":{"plugins":plugins,"commands":commands,"unnamed":unnamed,
        "duplicates":duplicates,"plugin_complete":p[5]=="1","reflection_members":visited,
        "reflection_complete":r[2]=="1","reflection_kinds":kinds,
        "public_reflection_probe":("verified","unavailable","uncertain")[purity],
        "modern_commands":modern,"modern_complete":m[2]=="1"}}
