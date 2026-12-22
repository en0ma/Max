"""Bounded acceptance oracles, never a production deformation implementation.

Native C4D performs animation and Skin evaluation. These fixtures compare its
results with simple, independently specified object-space linear blend poses.
"""
import math
import secrets
from pathlib import Path
from types import SimpleNamespace
from host.cinema4d import native_skin_acceptance as skin
from host.cinema4d.native_external_acceptance import bind, value

MAPS = [[0.,1.,1/3,2/3,1/3,0.], [0.,0.,2/3,1/3,2/3,1.]]
ANIMATIONS = {
    'rotation_blend': ((0,'ID_BASEOBJECT_REL_ROTATION','z',(0.,math.pi/2,0.)),
                       (1,'ID_BASEOBJECT_REL_ROTATION','z',(0.,0.,-math.pi/2))),
    'scale_blend': ((0,'ID_BASEOBJECT_REL_SCALE','x',(1.,1.5,.75)),
                    (1,'ID_BASEOBJECT_REL_SCALE','y',(1.,.5,2.))),
}


def close(actual, expected, tolerance=1e-5):
    return (type(actual) is list and len(actual) == len(expected) and
            all(type(x) in (float,int) and math.isfinite(x) and abs(x-y) <= tolerance
                for x,y in zip(actual,expected)))


def point(matrix, xyz):
    return [matrix[r]+sum(matrix[3+3*k+r]*xyz[k] for k in range(3)) for r in range(3)]


def product(a, b):
    return point(a,b[:3])+[sum(a[3+3*k+r]*b[3+3*c+k] for k in range(3)) for c in range(3) for r in range(3)]


def specified_matrices(case, frame):
    # Three known planar/diagonal poses; no arbitrary rig solving here.
    root, child = skin.IDENTITY[:], skin.IDENTITY[:]
    child[1] = 100.
    if case == 'rotation_blend':
        for matrix, angle in ((root,(0.,math.pi/2,0.)[frame]), (child,(0.,0.,-math.pi/2)[frame])):
            c,s = math.cos(angle),math.sin(angle)
            matrix[3:9] = [c,-s,0.,s,c,0.]
    else:
        root[3] = (1.,1.5,.75)[frame];child[7] = (1.,.5,2.)[frame]
    return [root,product(root,child)]


def evaluate(call, doc, name, state, case):
    mesh = skin.find_named(call,doc,name)
    joints = [skin.find_named(call,doc,name+' joint '+str(i)) for i in range(2)]
    samples = []
    for frame in range(3):
        call('set_time',doc,frame/state['fps'])
        skin.check(value(call,'evaluate',doc,None,True,True,True,0) is True,'skin_deformation')
        matrices = [value(call,'get_mg',joint) for joint in joints]
        skin.check(all(close(a,b) for a,b in zip(matrices,specified_matrices(case,frame))),'skin_joint_pose')
        for index,parameter,component,motion in ANIMATIONS[case]:
            actual = value(call,'get_rot' if parameter.endswith('ROTATION') else 'get_scale',joints[index])
            expected = [0.,0.,0.] if parameter.endswith('ROTATION') else [1.,1.,1.]
            expected['xyz'.index(component)] = motion[frame]
            skin.check(close(actual,expected),'skin_joint_pose')
        page = value(call,'deform_cache_points',mesh,0,6)
        faces = value(call,'deform_cache_points',mesh,0,dict(faces=2))
        skin.check(type(page) is dict and page.get('frame') == frame and page.get('fps') == state['fps']
                   and page.get('count') == 6 and page.get('offset') == 0,'skin_deformation')
        skin.check(type(faces) is dict and faces.get('frame') == frame and faces.get('fps') == state['fps']
                   and faces.get('count') == 2 and faces.get('offset') == 0 and faces.get('point_count') == 6
                   and faces.get('faces') == skin.FACES,'skin_deformation')
        expected = skin.POINTS[:3]
        for p in range(1,6):
            xyz = skin.POINTS[3*p:3*p+3]
            weights = [state['maps'][j][p] for j in range(2)]
            total = sum(weights)
            skin.check(abs(total-1.) <= 4e-5,'skin_authored_state')
            deformed = [point(matrices[j],point(state['rest'][j][36:48],xyz)) for j in range(2)]
            expected.extend(sum(weights[j]*deformed[j][r] for j in range(2))/total for r in range(3))
        skin.check(close(page.get('points'),expected,1e-4),'skin_deformation')
        skin.check(close(value(call,'get_mg',mesh),skin.IDENTITY) and
                   value(call,'mesh_point_slice',mesh,0,6) == skin.POINTS,'skin_deformation')
        samples.append(page['points'])
    skin.check(not close(samples[1],samples[0]) and not close(samples[2],samples[0]),'skin_deformation')
    return samples


def run_pose(args, source, identity, case, *, start=None):
    from host.cinema4d.native_mcp import launch
    if case not in ANIMATIONS:raise ValueError('unknown Skin pose fixture')
    start = start or launch
    local = SimpleNamespace(**vars(args));local.input=Path(source);local.resume=None
    name = 'OmniBridge Skin '+case+' '+secrets.token_hex(6)
    options = dict(maps=MAPS,animations=ANIMATIONS[case],settings=True)
    with start(local) as (worker,manifest,current):
        skin.check(current == identity,'scenario_build_identity')
        call,doc = bind(worker,manifest,current)
        skin.author(call,doc,name,**options)
        _,expected = skin.observe(call,doc,name,**options)
        receipt = call('save_copy',doc)
        skin.check(receipt['value'] is True,'scenario_save')
        artifact=receipt['artifact'];local.input=Path(artifact['path'])
    samples=None
    for _ in range(2):
        with start(local) as (worker,manifest,current):
            skin.check(current == identity,'scenario_reopen_identity')
            call,doc = bind(worker,manifest,current)
            _,observed = skin.observe(call,doc,name,**options)
            skin.check(observed == expected,'skin_reopen_state')
            actual = evaluate(call,doc,name,observed,case)
            skin.check(samples is None or all(close(a,b,1e-7) for a,b in zip(actual,samples)),'skin_reopen_state')
            samples=actual
    return dict(deformation_verified=True,fresh_process_reopen_verified=True,scene_sha256=artifact['sha256'],
                frames=[0,1,2],points=6,joints=2,animated_joints=2,unweighted_control_points=1,
                scope=case,skin_mode='linear_object_mesh_no_length_scaling')
