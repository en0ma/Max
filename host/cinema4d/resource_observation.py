"""Bounded resource-link observations for the trusted external editor.

Object and material IDs are scoped and durable; tag indices are observations
only. This is not a complete plugin dependency or deletion-safety proof.
"""
from host.cinema4d.external_document import inventory
from host.cinema4d.external_editor import Rejected,topology

MAX_RELATIONS=16384

def inspect_relationships(editor,object_id,offset,limit):
    editor.check()
    if topology(editor.doc)!=editor.initial_topology:raise RuntimeError("external scene topology changed")
    if object_id:editor.locate(object_id)
    rows,_,_=inventory(editor.doc)
    materials=editor.doc.GetMaterials()
    if len(rows)!=len(editor.object_order) or len(materials)!=len(editor.material_order):
        raise RuntimeError("resource identity mismatch")
    c4d=editor.c4d
    relations=[];seen_tags=0;unknown_tags=0;unresolved=0
    def add(row):
        if len(relations)>=MAX_RELATIONS:raise Rejected("resource relationship budget")
        relations.append(row)
    for obj,row in rows:
        source=editor.oid(editor.object_order[row["id"]-1])
        if object_id and source!=object_id:continue
        if row["parent"]:
            add({"source":source,"kind":"parent","target":editor.oid(editor.object_order[row["parent"]-1]),"resolved":True})
        for ordinal,tag in enumerate(obj.GetTags()):
            seen_tags+=1
            if seen_tags>MAX_RELATIONS:raise Rejected("resource tag observation budget")
            if tag.GetType()!=getattr(c4d,"Ttexture",None):
                unknown_tags+=1;continue
            material=tag.GetMaterial()
            matches=[ident for ident,native in zip(editor.material_order,materials) if native==material] if material is not None else []
            resolved=len(matches)==1
            if not resolved:unresolved+=1
            restriction=str(tag[c4d.TEXTURETAG_RESTRICTION])
            if len(restriction)>4096:raise Rejected("texture restriction limit")
            add({"source":source,"kind":"texture_material","target":editor.oid(matches[0],True) if resolved else "",
                 "resolved":resolved,"tag_ordinal":ordinal,"restriction":restriction})
    return {"object_id":object_id,"total":len(relations),"relationships":relations[offset:offset+limit],
            "next_offset":offset+limit if offset+limit<len(relations) else None,
            "unresolved_texture_links":unresolved,"other_tags_not_inspected":unknown_tags,
            "coverage":["object_parent","texture_material"],"complete_dependency_graph":False}
