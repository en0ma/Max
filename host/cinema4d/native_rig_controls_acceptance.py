"""Opt-in authored rig controls and independent native evaluation/reopen checks."""
from fractions import Fraction
import math
from pathlib import Path
import secrets
from types import SimpleNamespace
from host.cinema4d.native_external_acceptance import bind,value
from host.cinema4d.native_skin_acceptance import find_named
from host.cinema4d.native_skin_poses import close,point
from host.cinema4d.acceptance_diagnostics import AcceptanceFailure

DELETE_CASES=('target_delete','target_empty','target_duplicate')
BLENDS={'blend_quarter':.25,'blend':.5,'blend_three_quarters':.75}
CASES=('constraint','multi_constraint','target_editing',*DELETE_CASES,'ik','fk',*BLENDS,'ik3d','ik_branch','ik_deep_branch','ik_long')
PSR_CASES=('constraint','multi_constraint','target_editing',*DELETE_CASES)
MULTI_CASES=('multi_constraint','target_editing',*DELETE_CASES)
SPATIAL_CASES=('ik3d','ik_branch','ik_deep_branch','ik_long')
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
        flags=[];fields=[]
        for member in members:
            if member['path'] in (row['path'],weights[0]['path']):continue
            flag=value(call,'parameter_get',tag,member['path'],0)
            if flag['kind'] in ('int32','vector'):
                fields.append(dict(path=member['path'],**flag))
                continue
            check(flag['kind']=='bool')
            flags.append(dict(path=member['path'],value=flag['value']))
        result.append(dict(path=row['path'],target=target['value'],weight_path=weights[0]['path'],weight=weight['value'],flags=flags,fields=fields))
    return result


def target_prior(rows):
    return [dict(target=r['target'],weight=r['weight'],flags=[f['value'] for f in r['flags']],
                 **({'fields':r['fields']} if r['fields'] else {})) for r in rows]


def weighted_targets(call,owner,weights):
    before=target_rows(call,owner);check(len(before)==len(weights))
    for row,weight in zip(before,weights):
        prior=dict(kind='real',value=row['weight']);desired=dict(kind='real',value=weight)
        if prior!=desired:
            check(value(call,'parameter_set',only_tag(call,owner),row['weight_path'],dict(kind='tag_parameter_edit',value=dict(before=prior,after=desired)),0) is True)


def delete_target(call,owner,index):
    before=target_rows(call,owner);check(len(before)==3,'rig_controls_target_delete')
    button=path(call,only_tag(call,owner),'ID_CA_CONSTRAINT_TAG_PSR_REMOVE')
    check(value(call,'cache_message',only_tag(call,owner),'MSG_DESCRIPTION_COMMAND',
                dict(action='constraint_delete_target',path=button,before=target_prior(before),index=index)) is True,'rig_controls_target_delete')
    after=target_rows(call,owner);survivors=[row for i,row in enumerate(before) if i!=index]
    check(len(after)==len(survivors),'rig_controls_target_delete')
    check([row_values(row) for row in after]==[row_values(row) for row in survivors],'rig_controls_target_delete')


def row_values(row):
    return (row['target'],row['weight'],[f['value'] for f in row['flags']],
            [(f['kind'],f['value']) for f in row['fields']])


def edit_targets(call,doc,owner):
    # Only this newly appended, empty and unedited final row may be removed.
    before=target_rows(call,owner)
    add=path(call,only_tag(call,owner),'ID_CA_CONSTRAINT_TAG_PSR_ADD')
    check(value(call,'cache_message',only_tag(call,owner),'MSG_DESCRIPTION_COMMAND',dict(action='constraint_add_target',path=add)) is True)
    check(len(target_rows(call,owner))==3)
    remove=path(call,only_tag(call,owner),'ID_CA_CONSTRAINT_TAG_PSR_REMOVE')
    check(value(call,'cache_message',only_tag(call,owner),'MSG_DESCRIPTION_COMMAND',dict(action='constraint_remove_target',path=remove)) is True)
    check(target_rows(call,owner)==before)
    weighted_targets(call,owner,(.25,.75))
    before=target_rows(call,owner)
    check(value(call,'parameter_set',only_tag(call,owner),before[0]['path'],dict(kind='constraint_reorder',
        value=dict(before=target_prior(before),order=[1,0])),0) is True)
    after=target_rows(call,owner)
    check([row_values(row) for row in after]==[row_values(row) for row in reversed(before)])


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


def chain_spec(case):
    if case=='ik_long':return [(' middle',[30.,40.,0.]),(' chain 2',[-30.,40.,0.]),(' chain 3',[30.,40.,0.]),(' chain 4',[-30.,40.,0.]),(' tip',[0.,40.,0.])]
    return [(' middle',[30.,90.,0.]),(' tip',[-30.,90.,0.])]


def branch_spec(case):
    branches=[(' side','',[60.,0.,0.]),(' side child',' side',[0.,30.,0.])] if case in ('ik_branch','ik_deep_branch') else []
    if case=='ik_deep_branch':branches.extend([(' side grandchild',' side child',[0.,20.,5.]),(' side end',' side grandchild',[10.,10.,0.]),
                                             (' elbow side',' middle',[-30.,0.,20.]),(' elbow child',' elbow side',[0.,15.,0.])])
    return branches


def author(call,doc,name,case):
    call('set_time',doc,0.)
    if case in PSR_CASES:
        owner=object_(call,doc,name,position=[7.,11.,13.])
        goal=object_(call,doc,name+' goal',position=[0.,50.,0.])
        value(call,'insert_tag',owner,value(call,'alloc_tag',doc,'Tcaconstraint'),None)
        for identifier,desired in PSR_PARAMETERS.items():scalar(call,owner,identifier,desired)
        link(call,owner,sole_visible_link(call,owner),goal)
        animate(call,goal,'ID_BASEOBJECT_REL_POSITION','x',GOAL_X)
        if case in MULTI_CASES:
            second=object_(call,doc,name+' second goal',position=[100.,50.,0.])
            before=visible_links(call,owner)
            button=path(call,only_tag(call,owner),'ID_CA_CONSTRAINT_TAG_PSR_ADD')
            check(value(call,'cache_message',only_tag(call,owner),'MSG_DESCRIPTION_COMMAND',dict(action='constraint_add_target',path=button)) is True)
            after=visible_links(call,owner)
            added=[field for field in after if field not in before]
            check(len(after)==len(before)+1 and len(added)==1)
            if case!='target_empty':link(call,owner,added[0],goal if case=='target_duplicate' else second)
            if case=='target_editing':edit_targets(call,doc,owner)
            if case in DELETE_CASES:
                third=object_(call,doc,name+' third goal',position=[-100.,50.,0.])
                check(value(call,'cache_message',only_tag(call,owner),'MSG_DESCRIPTION_COMMAND',dict(action='constraint_add_target',path=button)) is True)
                fields=visible_links(call,owner);check(len(fields)==3)
                link(call,owner,fields[-1],third)
                middle=target_rows(call,owner)[1]['weight'] if case=='target_empty' else .5
                weighted_targets(call,owner,(.25,middle,.75))
    else:
        owner=object_(call,doc,name,'Ojoint',position=[0.,0.,0.])
        tip=owner;nodes={'':owner}
        for suffix,position in chain_spec(case):tip=nodes[suffix]=object_(call,doc,name+suffix,'Ojoint',tip,position)
        for suffix,parent,position in branch_spec(case):nodes[suffix]=object_(call,doc,name+suffix,'Ojoint',nodes[parent],position)
        goal=object_(call,doc,name+' goal',position=[0.,180.,0.])
        pole=object_(call,doc,name+' pole',position=[0.,0.,200.])
        value(call,'insert_tag',owner,value(call,'alloc_tag',doc,'Tcaik'),None)
        for identifier,desired in IK_PARAMETERS.items():
            if identifier=='ID_CA_IK_TAG_SOLVER' and case in SPATIAL_CASES:desired=dict(kind='enum_symbol',value='ID_CA_IK_TAG_SOLVER_3D')
            scalar(call,owner,identifier,desired)
        for identifier,target in (('ID_CA_IK_TAG_TIP',tip),('ID_CA_IK_TAG_TARGET',goal),('ID_CA_IK_TAG_POLE',pole)):
            if identifier=='ID_CA_IK_TAG_POLE' and case in SPATIAL_CASES:continue
            link(call,owner,path(call,only_tag(call,owner),identifier),target)
        scalar(call,owner,'ID_CA_IK_TAG_IKFK',dict(kind='real',value=0. if case=='fk' else BLENDS.get(case,1.)))
        animate(call,goal,'ID_BASEOBJECT_REL_POSITION','x',GOAL_X)
        animate(call,goal,'ID_BASEOBJECT_REL_POSITION','y',GOAL_Y)
        if case in SPATIAL_CASES:animate(call,goal,'ID_BASEOBJECT_REL_POSITION','z',GOAL_Z)
        if case in ('fk',*BLENDS):animate(call,owner,'ID_BASEOBJECT_REL_ROTATION','z',FK_ANGLES)


def observe(call,doc,name,case,*,before_delete=False):
    names=[name,name+' goal'] if case in PSR_CASES else [name,*(name+s for s,_ in chain_spec(case)),name+' goal',name+' pole']
    if case in MULTI_CASES:names.append(name+' second goal')
    if case in DELETE_CASES:names.append(name+' third goal')
    names.extend(name+s for s,_,_ in branch_spec(case))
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
    if case in PSR_CASES:check(len(fields)==(3 if before_delete and case in DELETE_CASES else 2 if case in MULTI_CASES else 1),'rig_controls_reopen')
    for index,field in enumerate(fields):
        target=value(call,'parameter_get',only_tag(call,owner),field,0)
        empty=before_delete and case=='target_empty' and index==1
        check(target['kind']=='link' and (target['value'] is None)==empty,'rig_controls_reopen')
        state['links'][field]=None if empty else value(call,'get_name',target['value'])
    if case in DELETE_CASES:
        expected=[name+' goal',name+' third goal']
        if before_delete:
            expected.insert(1,{'target_delete':name+' second goal','target_empty':None,'target_duplicate':name+' goal'}[case])
        check(list(state['links'].values())==expected,'rig_controls_reopen')
    if case in ('target_editing',*DELETE_CASES):
        state['targets']=[dict(path=r['path'],target=None if r['target'] is None else value(call,'get_name',r['target']),weight_path=r['weight_path'],weight=r['weight'],flags=r['flags'],fields=r['fields']) for r in target_rows(call,owner)]
        weights=[.75,.25] if case=='target_editing' else [.25,.5,.75] if before_delete else [.25,.75]
        if before_delete and case=='target_empty':
            # Keep the SDK's empty-slot default and compare it across reopen.
            weights[1]=state['targets'][1]['weight']
            check(0<=weights[1]<=1,'rig_controls_reopen')
        check([r['weight'] for r in state['targets']]==weights,'rig_controls_reopen')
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
            if case in MULTI_CASES:
                second=value(call,'get_mg',find_named(call,doc,name+' second goal'))
                check(close(second[:3],[100.,50.,0.]),'rig_controls_evaluation')
                if case in DELETE_CASES:
                    third=value(call,'get_mg',find_named(call,doc,name+' third goal'))
                    check(close(third[:3],[-100.,50.,0.]),'rig_controls_evaluation')
                    expected=[.25*a+.75*b for a,b in zip(expected,third[:3])]
                else:expected=[(.25*a+.75*b) if case=='target_editing' else (a+b)/2 for a,b in zip(expected,second[:3])]
            check(close(actual[:3],expected),'rig_controls_evaluation')
        else:
            chain=[value(call,'get_mg',find_named(call,doc,name+suffix)) for suffix,_ in chain_spec(case)]
            middle=chain[0];tip=chain[-1]
            check(close(actual[:3],[0.,0.,0.]),'rig_controls_evaluation')
            for a,b,(_,position) in zip([actual,*chain[:-1]],chain,chain_spec(case)):
                check(abs(math.dist(a[:3],b[:3])-math.sqrt(sum(v*v for v in position)))<=1e-3,'rig_controls_evaluation')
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
                    check(blend==dict(kind='real',value=BLENDS[case]),'rig_controls_blend')
                if frame:check(not close(tip[:3],expected,1e-3),'rig_controls_evaluation')
            branch_matrices=[]
            for suffix,parent,position in branch_spec(case):
                node=find_named(call,doc,name+suffix);parent_matrix=value(call,'get_mg',find_named(call,doc,name+parent));matrix=value(call,'get_mg',node)
                check(close(value(call,'get_pos',node),position) and close(value(call,'get_rot',node),[0.,0.,0.]) and
                      close(value(call,'get_scale',node),[1.,1.,1.]) and close(matrix[:3],point(parent_matrix,position)),'rig_controls_branch')
                branch_matrices+=matrix
            actual=actual+[v for matrix in chain for v in matrix]+branch_matrices
        samples.append(actual+target)
    check(not close(samples[0],samples[1]),'rig_controls_evaluation')
    return samples


def run_case(args,source,identity,case,*,start=None,blend_poses=None):
    from host.cinema4d.native_mcp import launch
    start=start or launch
    local=SimpleNamespace(**vars(args));local.input=Path(source);local.resume=None
    name='OmniBridge '+case+' '+secrets.token_hex(6)
    with start(local) as (worker,manifest,current):
        check(current==identity,'scenario_build_identity');call,doc=bind(worker,manifest,current)
        author(call,doc,name,case);expected=observe(call,doc,name,case,before_delete=case in DELETE_CASES)
        receipt=call('save_copy',doc);check(receipt['value'] is True,'scenario_save')
        artifact=receipt['artifact'];local.input=Path(artifact['path'])
    if case in DELETE_CASES:
        # Reopened targets carry no creation receipts. Delete the selected
        # middle row, save authored state, then independently reopen twice.
        with start(local) as (worker,manifest,current):
            check(current==identity,'scenario_reopen_identity');call,doc=bind(worker,manifest,current)
            check(observe(call,doc,name,case,before_delete=True)==expected,'rig_controls_reopen')
            delete_target(call,find_named(call,doc,name),1);expected=observe(call,doc,name,case)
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
    if case in BLENDS and blend_poses is not None:
        # Each sample ends in the tip and goal world matrices. Compare
        # animated frames only, since both endpoints coincide at frame zero.
        tips=[sample[-24:-21] for sample in samples[1:]]
        for prior in blend_poses.values():
            check(all(not close(a,b,1e-3) for a,b in zip(prior,tips)),'rig_controls_blend')
        blend_poses[case]=tips
    return dict(evaluation_verified=True,fresh_process_reopen_verified=True,scene_sha256=artifact['sha256'],frames=[0,1,2],scope=case,
                authored_processes=2 if case in DELETE_CASES else 1,evaluation_processes=2,
                **({'deleted_index':1,'deletion_after_reopen':True,'targets_remaining':2} if case in DELETE_CASES else {}),
                **({'chain_joints':1+len(chain_spec(case)),'side_joints':len(branch_spec(case))} if case not in PSR_CASES else {}),
                **({'blend_check':'interior_pose_not_endpoint_and_reachable','blend':BLENDS[case]} if case in BLENDS else {}))


def run_rig_controls(args,source,identity,*,start=None):
    cases={};blend_poses={}
    for case in CASES:
        try:cases[case]=run_case(args,source,identity,case,start=start,blend_poses=blend_poses)
        except Exception as exc:
            exc.acceptance_case=case
            raise
    return dict(evaluation_verified=True,fresh_process_reopen_verified=True,scene_sha256=cases['constraint']['scene_sha256'],
                distinct_blends_verified=set(blend_poses)==set(BLENDS),cases=cases)
