"""Desktop PSR/IK authoring and discrete native timeline acceptance clients."""
import math
from fractions import Fraction
from host.cinema4d.native_rig_controls_acceptance import PSR_PARAMETERS,IK_PARAMETERS

FRAMES=(0,12,24)
GOAL_X=(0.,40.,-40.)
GOAL_Y=(180.,160.,150.)


def check(condition,message):
    if not condition:raise RuntimeError(message)


def close(a,b):
    return len(a)==len(b) and all(math.isfinite(x) and abs(x-y)<=1e-4 for x,y in zip(a,b))


async def only_tag(call,owner):
    tag=await call('first_tag',owner)
    check(tag is not None and await call('next_tag',tag) is None,'desktop rig tag membership')
    return tag


async def path(call,node,identifier):
    row=await call('description_at',node,'ident:'+identifier,0)
    check(row is not None,'desktop rig description')
    return row['path']


async def scalar(call,owner,identifier,desired):
    tag=await only_tag(call,owner);field=await path(call,tag,identifier)
    before=await call('parameter_get',tag,field,0)
    if before!=desired:
        check(await call('parameter_set',tag,field,dict(kind='tag_parameter_edit',value=dict(before=before,after=desired)),0) is True,'desktop rig parameter edit')
    actual=await call('parameter_get',await only_tag(call,owner),field,0)
    # The compiled owner resolves enum symbols and verifies their exact SDK
    # values. Do not invent a host-side integer for a selected solver symbol.
    check(actual['kind']=='int32' and type(actual['value']) is int if desired['kind']=='enum_symbol' else actual==desired,'desktop rig parameter readback')


async def link(call,owner,field,target):
    tag=await only_tag(call,owner);before=await call('parameter_get',tag,field,0)
    check(before['kind']=='link','desktop rig link type')
    check(await call('parameter_set',tag,field,dict(kind='constraint_link_edit',value=dict(before=before['value'],after=target)),0) is True,'desktop rig link edit')
    check(await call('parameter_get',await only_tag(call,owner),field,0)==dict(kind='link',value=target),'desktop rig link readback')


async def links(call,owner):
    tag=await only_tag(call,owner);offset=0;fields=[]
    for _ in range(64):
        page=await call('description_at',tag,dict(offset=offset,count=12),0)
        fields.extend(row['path'] for row in page['rows'] if row['path'].split('/')[-1].split(':')[1]=='133')
        offset=page['next_offset']
        if offset is None:return fields
    raise RuntimeError('desktop rig description page budget')


async def object_(call,doc,name,kind='Onull',parent=None,position=None):
    node=await call('insert_object',doc,await call('alloc_object',doc,kind),parent,None,False,True)
    await call('set_name',node,name,True)
    if position is not None:await call('set_pos',node,position)
    return node


async def animate(call,node,axis,motion,fps):
    field=await path(call,node,'ID_BASEOBJECT_REL_POSITION')
    track=await call('insert_track',node,await call('alloc_track',node,dict(path=field,component=axis)))
    description=await call('track_description',track)
    for frame,value in zip(FRAMES,motion):
        track=await track_at(call,node,description)
        check(track is not None and await call('track_add_key',track,frame,dict(value=value,interpolation='LINEAR'))==value,'desktop rig key insertion')
    page=await call('track_curve',await track_at(call,node,description),0,8)
    check(page['count']==3 and len(page['keys'])==3 and [r['value'] for r in page['keys']]==list(motion),'desktop rig curve readback')
    check(all(r['interpolation']=='LINEAR' and Fraction(r['time']['numerator'],r['time']['denominator'])==Fraction(frame,fps)
              for frame,r in zip(FRAMES,page['keys'])),'desktop rig key timing')


async def track_at(call,node,description):
    track=await call('first_track',node)
    for _ in range(8):
        if track is None:break
        if await call('track_description',track)==description:return track
        track=await call('next_track',track)
    raise RuntimeError('desktop rig track missing')


async def exercise(call,doc):
    fps=await call('get_fps',doc)
    check(type(fps) is int and 1<=fps<=240 and await call('get_time',doc)==0. and
          await call('get_min_time',doc)<=0. and await call('get_max_time',doc)>=24/fps,'desktop rig requires a stopped timeline at zero with 24 frames')
    check(await call('first_object',doc) is None,'desktop rig smoke requires a new empty document')
    owner=await object_(call,doc,'OmniBridge PSR Controller',position=[7.,11.,13.])
    goal=await object_(call,doc,'OmniBridge PSR Goal',position=[0.,50.,0.])
    await call('insert_tag',owner,await call('alloc_tag',doc,'Tcaconstraint'),None)
    for identifier,desired in PSR_PARAMETERS.items():await scalar(call,owner,identifier,desired)
    fields=await links(call,owner);check(len(fields)==1,'desktop initial PSR slot')
    await link(call,owner,fields[0],goal)
    # Exercise public dynamic shape changes with tag Undo, while retaining the
    # assigned first row. No dynamic ID stride is assumed.
    for action,identifier,count in (('constraint_add_target','ID_CA_CONSTRAINT_TAG_PSR_ADD',2),('constraint_remove_target','ID_CA_CONSTRAINT_TAG_PSR_REMOVE',1)):
        button=await path(call,await only_tag(call,owner),identifier)
        check(await call('cache_message',await only_tag(call,owner),'MSG_DESCRIPTION_COMMAND',dict(action=action,path=button)) is True,'desktop PSR target action')
        check(len(await links(call,owner))==count,'desktop PSR target shape')
    check(await call('parameter_get',await only_tag(call,owner),fields[0],0)==dict(kind='link',value=goal),'desktop PSR target preserved')
    follower=await object_(call,doc,'OmniBridge Rig Follower','Ocube',owner)
    dimensions=await path(call,follower,'PRIM_CUBE_LEN')
    check(await call('parameter_set',follower,dimensions,dict(kind='vector',value=[20.,20.,20.]),0) is True,'desktop rig follower shape')
    await animate(call,goal,'x',GOAL_X,fps)
    root=await object_(call,doc,'OmniBridge IK Root','Ojoint',position=[0.,0.,0.])
    middle=await object_(call,doc,'OmniBridge IK Middle','Ojoint',root,[30.,90.,0.])
    tip=await object_(call,doc,'OmniBridge IK Tip','Ojoint',middle,[-30.,90.,0.])
    ik_goal=await object_(call,doc,'OmniBridge IK Goal',position=[0.,180.,0.])
    pole=await object_(call,doc,'OmniBridge IK Pole',position=[0.,0.,200.])
    await call('insert_tag',root,await call('alloc_tag',doc,'Tcaik'),None)
    for identifier,desired in IK_PARAMETERS.items():await scalar(call,root,identifier,desired)
    for identifier,target in (('ID_CA_IK_TAG_TIP',tip),('ID_CA_IK_TAG_TARGET',ik_goal),('ID_CA_IK_TAG_POLE',pole)):
        await link(call,root,await path(call,await only_tag(call,root),identifier),target)
    await scalar(call,root,'ID_CA_IK_TAG_IKFK',dict(kind='real',value=1.))
    await animate(call,ik_goal,'x',GOAL_X,fps);await animate(call,ik_goal,'y',GOAL_Y,fps)
    return dict(verified=True,scenario='rigging',psr_controller=owner,psr_goal=goal,follower=follower,
                ik_root=root,ik_middle=middle,ik_tip=tip,ik_goal=ik_goal,keys=9,fps=fps,
                target_shape_verified=True,controls_and_links_verified=True,curve_readback_verified=True,
                solver_evaluation_verified=False,undo_redo_verified=False,viewport_verified=False)


async def preview(call,doc):
    report=await exercise(call,doc);samples=[]
    for frame,x,y in zip(FRAMES,GOAL_X,GOAL_Y):
        await call('set_time',doc,frame/report['fps'])
        check(abs(await call('get_time',doc)-frame/report['fps'])<=1e-7,'desktop preview time readback')
        follower=(await call('get_mg',report['follower']))[:3]
        goal=(await call('get_mg',report['psr_goal']))[:3]
        check(close(goal,[x,50.,0.]) and close(follower,goal),'desktop PSR native evaluation')
        root=(await call('get_mg',report['ik_root']))[:3];middle=(await call('get_mg',report['ik_middle']))[:3]
        tip=(await call('get_mg',report['ik_tip']))[:3];target=(await call('get_mg',report['ik_goal']))[:3]
        check(close(root,[0.,0.,0.]) and close(target,[x,y,0.]) and close(tip,target),'desktop IK endpoint evaluation')
        check(all(abs(math.dist(a,b)-math.sqrt(9000.))<=1e-3 for a,b in ((root,middle),(middle,tip))),'desktop IK segment evaluation')
        samples.append(dict(frame=frame,psr=follower,ik=tip))
    report.update(scenario='timeline',frames=list(FRAMES),samples=samples,solver_evaluation_verified=True,
                  discrete_preview_verified=True,continuous_playback_verified=False,native_save_reload_verified=False,
                  authoring_requires_fresh_session=True)
    return report
