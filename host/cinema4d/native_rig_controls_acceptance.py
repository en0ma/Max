"""Opt-in authored rig controls and independent native evaluation/reopen checks."""
from fractions import Fraction
import math
from pathlib import Path
import secrets
from types import SimpleNamespace
from host.cinema4d.native_external_acceptance import bind,value
from host.cinema4d.native_skin_acceptance import find_named
from host.cinema4d.native_skin_poses import close
from host.cinema4d.acceptance_diagnostics import AcceptanceFailure

CASES=('constraint','multi_constraint','target_editing','ik','fk','blend','ik3d','ik_branch')
PSR_CASES=('constraint','multi_constraint','target_editing')
SPATIAL_CASES=('ik3d','ik_branch')
GOAL_X=(0.,40.,-40.)
GOAL_Y=(180.,160.,150.)
GOAL_Z=(0.,20.,-15.)
FK_ANGLES=(0.,.2,-.2)
PSR_PARAMETERS={
    'ID_CA_CONSTRAINT_TAG_PSR':dict(kind='bool',value=True),
    'ID_CA_CONSTRAINT_TAG_PSR_MAINTAIN':dict(kind='bool',value=False),
    'ID_CA_CONSTRAINT_TAG_PSR_TWEIGHT':dict(kind='real',value=1.),
    'ID_CA_CONSTRAINT_TAG_LOCAL_P':dict(kind='bool',value=False),
    'ID_CA_CONSTRAINT_TAG_PSR_P_OFFSET':dict(kind='vector',value=[0.,0.,0.]),
    **{key:dict(kind='bool',value=True) for key in ('ID_CA_CONSTRAINT_TAG_PSR_CONSTRAIN_P_X','ID_CA_CONSTRAINT_TAG_PSR_CONSTRAIN_P_Y','ID_CA_CONSTRAINT_TAG_PSR_CONSTRAIN_P_Z')},
}
IK_PARAMETERS={
    'ID_CA_IK_TAG_ENABLE':dict(kind='bool',value=True),
    'ID_CA_IK_TAG_SPLINE':dict(kind='bool',value=False),
    'ID_CA_IK_TAG_SOLVER':dict(kind='enum_symbol',value='ID_CA_IK_TAG_SOLVER_2D'),
    'ID_CA_IK_TAG_STRENGTH':dict(kind='real',value=1.),
}


def check(condition,label='rig_controls_setup'):
    if not condition:raise AcceptanceFailure(label,label)


def only_tag(call, owner):
    tag=value(call,'first_tag',owner)
    check(tag is not None and value(call,'next_tag',tag) is None)
    return tag


def path(call, owner, identifier):
    row=value(call,'description_at',owner,'ident:'+identifier,0)
    check(row is not None)
    return row['path']


def scalar(call, owner, identifier, desired):
    tag=only_tag(call,owner);field=path(call,tag,identifier)
    before=value(call,'parameter_get',tag,field,0)
    if before!=desired:
        check(value(call,'parameter_set',tag,field,dict(kind='tag_parameter_edit',value=dict(before=before,after=desired)),0) is True)
    return field


def link(call, owner, field, target):
    tag=only_tag(call,owner);before=value(call,'parameter_get',tag,field,0)
    check(before['kind']=='link')
    check(value(call,'parameter_set',tag,field,dict(kind='constraint_link_edit',value=dict(before=before['value'],after=target)),0) is True)
    check(value(call,'parameter_get',only_tag(call,owner),field,0)==dict(kind='link',value=target))


def visible_links(call, owner):
    # Discover the dynamic target slot; never guess its numeric ID or label.
    # DTYPE_BASELISTLINK (133) is the public declared type in the DescID codec.
    tag=only_tag(call,owner);offset=0;candidates=[]
    for _ in range(64):
        page=value(call,'description_at',tag,dict(offset=offset,count=12),0)
        for row in page['rows']:
            if row['path'].split('/')[-1].split(':')[1]=='133':
                current=value(call,'parameter_get',tag,row['path'],0)
                if current['kind']=='link':candidates.append(row['path'])
        offset=page['next_offset']
        if offset is None:break
    else:check(False)
    check(len(candidates)==len(set(candidates)))
    return candidates


def sole_visible_link(call,owner):
    candidates=visible_links(call,owner);check(len(candidates)==1)
    return candidates[0]


def target_rows(call,owner):
    tag=only_tag(call,owner);rows=[];offset=0
    for _ in range(128):
        page=value(call,'description_at',tag,dict(offset=offset,count=8,groups=True),0)
        rows.extend(page['rows']);offset=page['next_offset']
        if offset is None:break
    else:check(False)
    result=[]
    for row in rows:
        if row['path'].split(':')[1]!='133':continue
        group=row.get('group');check(group is not None)
        members=[r for r in rows if r.get('group')==group]
        links=[r for r in members if r['path'].split(':')[1]=='133']
        weights=[r for r in members if r['path'].split(':')[1]=='19']
        check(len(links)==1 and len(weights)==1)
        target=value(call,'parameter_get',tag,row['path'],0)
        weight=value(call,'parameter_get',tag,weights[0]['path'],0)
        check(target['kind']=='link' and weight['kind']=='real')
        flags=[]
        for member in members:
            if member['path'] in (row['path'],weights[0]['path']):continue
            flag=value(call,'parameter_get',tag,member['path'],0);check(flag['kind']=='bool')
            flags.append(dict(path=member['path'],value=flag['value']))
        result.append(dict(path=row['path'],target=target['value'],weight_path=weights[0]['path'],weight=weight['value'],flags=flags))
    return result


def edit_targets(call,doc,owner):
    # Only this newly appended, empty and unedited final row may be removed.
    before=target_rows(call,owner)
    add=path(call,only_tag(call,owner),'ID_CA_CONSTRAINT_TAG_PSR_ADD')
    check(value(call,'cache_message',only_tag(call,owner),'MSG_DESCRIPTION_COMMAND',dict(action='constraint_add_target',path=add)) is True)
    check(len(target_rows(call,owner))==3)
    remove=path(call,only_tag(call,owner),'ID_CA_CONSTRAINT_TAG_PSR_REMOVE')
    check(value(call,'cache_message',only_tag(call,owner),'MSG_DESCRIPTION_COMMAND',dict(action='constraint_remove_target',path=remove)) is True)
    check(target_rows(call,owner)==before)
    for row,weight in zip(before,(.25,.75)):
        prior=dict(kind='real',value=row['weight']);desired=dict(kind='real',value=weight)
        check(value(call,'parameter_set',only_tag(call,owner),row['weight_path'],dict(kind='tag_parameter_edit',value=dict(before=prior,after=desired)),0) is True)
    before=target_rows(call,owner)
    check(value(call,'parameter_set',only_tag(call,owner),before[0]['path'],dict(kind='constraint_reorder',
        value=dict(before=[dict(target=r['target'],weight=r['weight'],flags=[f['value'] for f in r['flags']]) for r in before],order=[1,0])),0) is True)
    after=target_rows(call,owner)
    check([r['target'] for r in after]==[r['target'] for r in reversed(before)] and [r['weight'] for r in after]==[.75,.25] and
          [[f['value'] for f in r['flags']] for r in after]==[[f['value'] for f in r['flags']] for r in reversed(before)])


def object_(call,doc,name,kind='Onull',parent=None,position=None):
    node=value(call,'insert_object',doc,value(call,'alloc_object',doc,kind),parent,None,False,True)
    call('set_name',node,name,True)
    if position is not None:call('set_pos',node,position)
    return node


def tracks(call, node):
    result={};seen=set();track=value(call,'first_track',node)
    while track is not None:
        check(track not in seen and len(seen)<16);seen.add(track)
        description=value(call,'track_description',track)
        check(description not in result);result[description]=track
        track=value(call,'next_track',track)
    return result


def animate(call,node,parameter,axis,motion):
    field=path(call,node,parameter)
    track=value(call,'insert_track',node,value(call,'alloc_track',node,dict(path=field,component=axis)))
    description=value(call,'track_description',track)
    for frame,number in enumerate(motion):
        current=tracks(call,node)
        check(description in current)
        check(value(call,'track_add_key',current[description],frame,dict(value=number,interpolation='LINEAR'))==number)


def author(call,doc,name,case):
    call('set_time',doc,0.)
    if case in PSR_CASES:
        owner=object_(call,doc,name,position=[7.,11.,13.])
        goal=object_(call,doc,name+' goal',position=[0.,50.,0.])
        value(call,'insert_tag',owner,value(call,'alloc_tag',doc,'Tcaconstraint'),None)
        for identifier,desired in PSR_PARAMETERS.items():scalar(call,owner,identifier,desired)
        link(call,owner,sole_visible_link(call,owner),goal)
        animate(call,goal,'ID_BASEOBJECT_REL_POSITION','x',GOAL_X)
        if case in ('multi_constraint','target_editing'):
            second=object_(call,doc,name+' second goal',position=[100.,50.,0.])
            before=visible_links(call,owner)
            button=path(call,only_tag(call,owner),'ID_CA_CONSTRAINT_TAG_PSR_ADD')
            check(value(call,'cache_message',only_tag(call,owner),'MSG_DESCRIPTION_COMMAND',dict(action='constraint_add_target',path=button)) is True)
            after=visible_links(call,owner)
            added=[field for field in after if field not in before]
            check(len(after)==len(before)+1 and len(added)==1)
            link(call,owner,added[0],second)
            if case=='target_editing':edit_targets(call,doc,owner)
    else:
        owner=object_(call,doc,name,'Ojoint',position=[0.,0.,0.])
        middle=object_(call,doc,name+' middle','Ojoint',owner,[30.,90.,0.])
        tip=object_(call,doc,name+' tip','Ojoint',middle,[-30.,90.,0.])
        if case=='ik_branch':
            side=object_(call,doc,name+' side','Ojoint',owner,[60.,0.,0.])
            object_(call,doc,name+' side child','Ojoint',side,[0.,30.,0.])
        goal=object_(call,doc,name+' goal',position=[0.,180.,0.])
        pole=object_(call,doc,name+' pole',position=[0.,0.,200.])
        value(call,'insert_tag',owner,value(call,'alloc_tag',doc,'Tcaik'),None)
        for identifier,desired in IK_PARAMETERS.items():
            if identifier=='ID_CA_IK_TAG_SOLVER' and case in SPATIAL_CASES:desired=dict(kind='enum_symbol',value='ID_CA_IK_TAG_SOLVER_3D')
            scalar(call,owner,identifier,desired)
        for identifier,target in (('ID_CA_IK_TAG_TIP',tip),('ID_CA_IK_TAG_TARGET',goal),('ID_CA_IK_TAG_POLE',pole)):
            if identifier=='ID_CA_IK_TAG_POLE' and case in SPATIAL_CASES:continue
            link(call,owner,path(call,only_tag(call,owner),identifier),target)
        scalar(call,owner,'ID_CA_IK_TAG_IKFK',dict(kind='real',value=0. if case=='fk' else .5 if case=='blend' else 1.))
        animate(call,goal,'ID_BASEOBJECT_REL_POSITION','x',GOAL_X)
        animate(call,goal,'ID_BASEOBJECT_REL_POSITION','y',GOAL_Y)
        if case in SPATIAL_CASES:animate(call,goal,'ID_BASEOBJECT_REL_POSITION','z',GOAL_Z)
        if case in ('fk','blend'):animate(call,owner,'ID_BASEOBJECT_REL_ROTATION','z',FK_ANGLES)


def observe(call,doc,name,case):
    names=[name,name+' goal'] if case in PSR_CASES else [name,name+' middle',name+' tip',name+' goal',name+' pole']
    if case in ('multi_constraint','target_editing'):names.append(name+' second goal')
    if case=='ik_branch':names.extend([name+' side',name+' side child'])
    nodes=[find_named(call,doc,n) for n in names]
    state=dict(fps=value(call,'get_fps',doc),nodes=[],parameters={},links={},curves={})
    check(type(state['fps']) is int and 1<=state['fps']<=240,'rig_controls_reopen')
    for node,n in zip(nodes,names):
        parent=value(call,'up',node)
        state['nodes'].append(dict(name=n,parent=None if parent is None else value(call,'get_name',parent),
                                   position=value(call,'get_pos',node),rotation=value(call,'get_rot',node),scale=value(call,'get_scale',node)))
        curves=[]
        for description,track in tracks(call,node).items():
            page=value(call,'track_curve',track,0,8)
            check(page['count']==3 and len(page['keys'])==3,'rig_controls_reopen')
            for frame,key in enumerate(page['keys']):
                check(key['interpolation']=='LINEAR' and Fraction(key['time']['numerator'],key['time']['denominator'])==Fraction(frame,state['fps']),'rig_controls_reopen')
            curves.append((description,page['keys']))
        state['curves'][n]=curves
    owner=nodes[0]
    identifiers=PSR_PARAMETERS if case in PSR_CASES else (*IK_PARAMETERS,'ID_CA_IK_TAG_IKFK')
    for identifier in identifiers:
        tag=only_tag(call,owner);field=path(call,tag,identifier)
        state['parameters'][identifier]=value(call,'parameter_get',tag,field,0)
    fields=visible_links(call,owner) if case in PSR_CASES else [path(call,only_tag(call,owner),i) for i in (('ID_CA_IK_TAG_TIP','ID_CA_IK_TAG_TARGET') if case in SPATIAL_CASES else ('ID_CA_IK_TAG_TIP','ID_CA_IK_TAG_TARGET','ID_CA_IK_TAG_POLE'))]
    if case in PSR_CASES:check(len(fields)==(2 if case in ('multi_constraint','target_editing') else 1),'rig_controls_reopen')
    for field in fields:
        target=value(call,'parameter_get',only_tag(call,owner),field,0)
        check(target['kind']=='link' and target['value'] is not None,'rig_controls_reopen')
        state['links'][field]=value(call,'get_name',target['value'])
    if case=='target_editing':
        state['targets']=[dict(path=r['path'],target=value(call,'get_name',r['target']),weight_path=r['weight_path'],weight=r['weight'],flags=r['flags']) for r in target_rows(call,owner)]
        check([r['weight'] for r in state['targets']]==[.75,.25],'rig_controls_reopen')
    return state


def evaluate(call,doc,name,case,state):
    owner=find_named(call,doc,name);goal=find_named(call,doc,name+' goal');samples=[]
    for frame in range(3):
        call('set_time',doc,frame/state['fps'])
        check(value(call,'evaluate',doc,None,True,True,True,0) is True,'rig_controls_evaluation')
        actual=value(call,'get_mg',owner)
        target=value(call,'get_mg',goal)
        expected=[GOAL_X[frame],50.,0.] if case in PSR_CASES else [GOAL_X[frame],GOAL_Y[frame],GOAL_Z[frame] if case in SPATIAL_CASES else 0.]
        check(close(target[:3],expected),'rig_controls_evaluation')
        if case in PSR_CASES:
            if case in ('multi_constraint','target_editing'):
                second=value(call,'get_mg',find_named(call,doc,name+' second goal'))
                check(close(second[:3],[100.,50.,0.]),'rig_controls_evaluation')
                expected=[(.25*a+.75*b) if case=='target_editing' else (a+b)/2 for a,b in zip(expected,second[:3])]
            check(close(actual[:3],expected),'rig_controls_evaluation')
        else:
            middle=value(call,'get_mg',find_named(call,doc,name+' middle'))
            tip=value(call,'get_mg',find_named(call,doc,name+' tip'))
            check(close(actual[:3],[0.,0.,0.]),'rig_controls_evaluation')
            for a,b in ((actual,middle),(middle,tip)):
                check(abs(math.dist(a[:3],b[:3])-math.sqrt(9000.))<=1e-3,'rig_controls_evaluation')
            if case in ('ik',*SPATIAL_CASES):check(close(tip[:3],expected,1e-3),'rig_controls_evaluation')
            else:
                angle=FK_ANGLES[frame]
                fk=[180.*math.sin(angle),180.*math.cos(angle),0.]
                if case=='fk':check(close(tip[:3],fk,1e-4),'rig_controls_evaluation')
                elif frame:
                    # No invented linear IK/FK formula: require a genuine
                    # interior pose, in reach, distinct from both endpoints.
                    check(not close(tip[:3],fk,1e-3) and math.dist(tip[:3],[0.,0.,0.])<=2*math.sqrt(9000.)+1e-3,'rig_controls_blend')
                    blend=value(call,'parameter_get',only_tag(call,owner),path(call,only_tag(call,owner),'ID_CA_IK_TAG_IKFK'),0)
                    check(blend==dict(kind='real',value=.5),'rig_controls_blend')
                if frame:check(not close(tip[:3],expected,1e-3),'rig_controls_evaluation')
            if case=='ik_branch':
                side=find_named(call,doc,name+' side')
                from host.cinema4d.native_skin_poses import point
                check(close(value(call,'get_pos',side),[60.,0.,0.]) and close(value(call,'get_rot',side),[0.,0.,0.]) and
                      close(value(call,'get_scale',side),[1.,1.,1.]) and close(value(call,'get_mg',side)[:3],point(actual,[60.,0.,0.])),'rig_controls_branch')
                child=find_named(call,doc,name+' side child');side_matrix=value(call,'get_mg',side)
                check(close(value(call,'get_pos',child),[0.,30.,0.]) and close(value(call,'get_rot',child),[0.,0.,0.]) and
                      close(value(call,'get_scale',child),[1.,1.,1.]) and close(value(call,'get_mg',child)[:3],point(side_matrix,[0.,30.,0.])),'rig_controls_branch')
            actual=actual+middle+tip
        samples.append(actual+target)
    check(not close(samples[0],samples[1]),'rig_controls_evaluation')
    return samples


def run_case(args,source,identity,case,*,start=None):
    from host.cinema4d.native_mcp import launch
    start=start or launch
    local=SimpleNamespace(**vars(args));local.input=Path(source);local.resume=None
    name='OmniBridge '+case+' '+secrets.token_hex(6)
    with start(local) as (worker,manifest,current):
        check(current==identity,'scenario_build_identity');call,doc=bind(worker,manifest,current)
        author(call,doc,name,case);expected=observe(call,doc,name,case)
        receipt=call('save_copy',doc);check(receipt['value'] is True,'scenario_save')
        artifact=receipt['artifact'];local.input=Path(artifact['path'])
    samples=None
    for _ in range(2):
        with start(local) as (worker,manifest,current):
            check(current==identity,'scenario_reopen_identity');call,doc=bind(worker,manifest,current)
            observed=observe(call,doc,name,case);check(observed==expected,'rig_controls_reopen')
            actual=evaluate(call,doc,name,case,observed)
            check(samples is None or all(close(a,b,1e-6) for a,b in zip(actual,samples)),'rig_controls_reopen')
            samples=actual
    return dict(evaluation_verified=True,fresh_process_reopen_verified=True,scene_sha256=artifact['sha256'],frames=[0,1,2],scope=case,
                **({'blend_check':'interior_pose_not_endpoint_and_reachable','blend':.5} if case=='blend' else {}))


def run_rig_controls(args,source,identity,*,start=None):
    cases={}
    for case in CASES:
        try:cases[case]=run_case(args,source,identity,case,start=start)
        except Exception as exc:
            exc.acceptance_case=case
            raise
    return dict(evaluation_verified=True,fresh_process_reopen_verified=True,scene_sha256=cases['constraint']['scene_sha256'],cases=cases)
