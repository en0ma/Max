"""Opt-in native Skin deformation on an authored copy and fresh processes.

This initial fixture tests a two-joint chain under root translation. One
unweighted control point must stay still; weighted points must actually deform.
It does not establish bending, blended weights, scale compensation or IK.
"""
from fractions import Fraction
import math
import secrets
from pathlib import Path
from types import SimpleNamespace
from host.cinema4d.native_external_acceptance import bind, value
from host.cinema4d.native_rigging_acceptance import weight_tag
from host.cinema4d.acceptance_diagnostics import AcceptanceFailure

POINTS = [-20., 0., 0., 20., 0., 0., -20., 100., 0.,
          20., 100., 0., -20., 200., 0., 20., 200., 0.]
FACES = [0, 1, 3, 2, 2, 3, 5, 4]
IDENTITY = [0.,0.,0.,1.,0.,0.,0.,1.,0.,0.,0.,1.]
MAPS = [[0.,1.,0.,0.,0.,0.], [0.,0.,1.,1.,1.,1.]]
MOTION = (0., 10., -5.)
TRANSLATION = ((0, 'ID_BASEOBJECT_REL_POSITION', 'x', MOTION),)
SKIN_SETTINGS = {
    'ID_CA_SKIN_OBJECT_TYPE': 'ID_CA_SKIN_OBJECT_TYPE_LINEAR',
    'ID_CA_SKIN_OBJECT_COORD': 'ID_CA_SKIN_OBJECT_COORD_MESH',
    'ID_CA_SKIN_OBJECT_TRANSFORM': 'ID_CA_SKIN_OBJECT_TRANSFORM_OBJECT',
    'ID_CA_SKIN_OBJECT_SCALING': 'ID_CA_SKIN_OBJECT_SCALING_NONE',
}


def check(condition, label):
    if not condition:
        raise AcceptanceFailure(label, label)


def find_named(call, doc, name):
    seen = set()
    def walk(node, depth):
        while node is not None:
            check(node not in seen and len(seen) < 512 and depth <= 32, 'skin_authored_state')
            seen.add(node)
            if value(call, 'get_name', node) == name:
                return node
            found = walk(value(call, 'down', node), depth+1)
            if found is not None:
                return found
            node = value(call, 'next_object', node)
        return None
    node = walk(value(call, 'first_object', doc), 0)
    check(node is not None, 'skin_authored_state')
    return node


def author(call, doc, name, *, maps=MAPS, animations=None, settings=False):
    call('set_time', doc, 0.)
    check(value(call, 'get_time', doc) == 0., 'skin_setup')
    mesh = value(call, 'alloc_polygon', doc, 6, 2, POINTS, FACES)
    mesh = value(call, 'insert_object', doc, mesh, None, None, False, True)
    call('set_name', mesh, name, True)
    joints = []
    for index in range(2):
        joint = value(call, 'alloc_object', doc, 'Ojoint')
        joint = value(call, 'insert_object', doc, joint, joints[0] if joints else None, None, False, True)
        call('set_name', joint, name+' joint '+str(index), True)
        call('set_pos', joint, [0., 100. if index else 0., 0.])
        joints.append(joint)
    skin = value(call, 'alloc_object', doc, 'Oskin')
    skin = value(call, 'insert_object', doc, skin, mesh, None, False, True)
    call('set_name', skin, name+' skin', True)
    if settings:
        for parameter, symbol in SKIN_SETTINGS.items():
            path = value(call, 'description_at', skin, 'ident:'+parameter, 0)
            check(path is not None, 'skin_setup')
            check(value(call, 'parameter_set', skin, path['path'], dict(kind='enum_symbol', value=symbol), 0) is True, 'skin_setup')
    value(call, 'insert_tag', mesh, value(call, 'alloc_tag', doc, 'Tweights'), None)
    for index, joint in enumerate(joints):
        check(value(call, 'add_joint', weight_tag(call, mesh), joint) == index, 'skin_setup')
    geometry = value(call, 'weight_geometry_matrix', weight_tag(call, mesh))
    if geometry != IDENTITY:
        call('set_weight_geometry_matrix', weight_tag(call, mesh), geometry, IDENTITY)
    check(value(call, 'set_bind_pose', weight_tag(call, mesh), False) is True, 'skin_setup')
    before = []
    for index in range(2):
        prior = value(call, 'joint_weight_map', weight_tag(call, mesh), index, 0, 6)
        check(prior['count'] == 6 and prior['offset'] == 0 and len(prior['weights']) == 6, 'skin_setup')
        before.append(prior['weights'])
    tag = weight_tag(call, mesh)
    for index in range(2):
        request = dict(joints=joints, total_points=6, joint_index=index, offset=0,
                       before=before[index], after=maps[index])
        check(value(call, 'set_joint_weight_maps', tag, request) is (index == 1), 'skin_setup')
    for index, parameter, component, motion in animations or TRANSLATION:
        path = value(call, 'description_at', joints[index], 'ident:'+parameter, 0)
        check(path is not None, 'skin_setup')
        track = value(call, 'alloc_track', joints[index], dict(path=path['path'], component=component))
        value(call, 'insert_track', joints[index], track)
        for frame, position in enumerate(motion):
            track = value(call, 'first_track', joints[index])
            check(value(call, 'track_add_key', track, frame,
                        dict(value=position, interpolation='LINEAR')) == position, 'skin_setup')
    return mesh


def observe(call, doc, name, *, maps=MAPS, animations=None, settings=False):
    mesh = find_named(call, doc, name)
    joints = [find_named(call, doc, name+' joint '+str(index)) for index in range(2)]
    check(value(call, 'up', joints[1]) == joints[0], 'skin_authored_state')
    skin = find_named(call, doc, name+' skin')
    check(value(call, 'up', skin) == mesh, 'skin_authored_state')
    check(value(call, 'mesh_point_slice', mesh, 0, 6) == POINTS and
          value(call, 'mesh_face_slice', mesh, 0, 2) == FACES, 'skin_authored_state')
    tag = weight_tag(call, mesh)
    check(value(call, 'joint_count', tag) == 2, 'skin_authored_state')
    state = dict(fps=value(call, 'get_fps', doc), geometry=value(call, 'weight_geometry_matrix', tag),
                 rest=[], maps=[], keys=[])
    for index, joint in enumerate(joints):
        check(value(call, 'weight_joint', tag, index) == joint, 'skin_authored_state')
        page = value(call, 'joint_weight_map', tag, index, 0, 6)
        from host.cinema4d.native_rigging_acceptance import weight_matches
        check(page['count'] == 6 and page['offset'] == 0 and len(page['weights']) == 6 and
              all(weight_matches(a,b) for a,b in zip(maps[index],page['weights'])), 'skin_authored_state')
        state['maps'].append(page['weights'])
        state['rest'].append(value(call, 'joint_rest_state', tag, index))
    check(state['geometry'] == IDENTITY and type(state['fps']) is int and 1 <= state['fps'] <= 240, 'skin_authored_state')
    for index, parameter, component, motion in animations or TRANSLATION:
        track = value(call, 'first_track', joints[index])
        curve = value(call, 'track_curve', track, 0, 8)
        check(curve['count'] == 3 and len(curve['keys']) == 3, 'skin_authored_state')
        for frame, (key, position) in enumerate(zip(curve['keys'], motion)):
            check(key['value'] == position and key['interpolation'] == 'LINEAR' and
                  Fraction(key['time']['numerator'], key['time']['denominator']) == Fraction(frame, state['fps']),
                  'skin_authored_state')
        state['keys'].append(curve['keys'])
    if settings:
        state['settings'] = []
        for parameter in SKIN_SETTINGS:
            path = value(call, 'description_at', skin, 'ident:'+parameter, 0)
            check(path is not None, 'skin_authored_state')
            current = value(call, 'parameter_get', skin, path['path'], 0)
            check(current['kind'] == 'int32', 'skin_authored_state')
            state['settings'].append(current)
    return mesh, state


def deform(call, doc, mesh, fps):
    samples = []
    for frame, translation in enumerate(MOTION):
        call('set_time', doc, frame/fps)
        check(value(call, 'evaluate', doc, None, True, True, True, 0) is True, 'skin_deformation')
        page = value(call, 'deform_cache_points', mesh, 0, 6)
        faces = value(call, 'deform_cache_points', mesh, 0, dict(faces=2))
        check(type(page) is dict and page.get('frame') == frame and page.get('fps') == fps
              and page.get('count') == 6 and page.get('offset') == 0, 'skin_deformation')
        check(type(faces) is dict and faces.get('frame') == frame and faces.get('fps') == fps
              and faces.get('count') == 2 and faces.get('offset') == 0 and faces.get('point_count') == 6
              and faces.get('faces') == FACES, 'skin_deformation')
        expected = POINTS[:]
        for point in range(1, 6):
            expected[3*point] += translation
        actual = page.get('points')
        check(type(actual) is list and len(actual) == len(expected) and
              all(type(x) in (float, int) and math.isfinite(x) and abs(x-y) <= 1e-5
                  for x,y in zip(actual, expected)), 'skin_deformation')
        # A transform-only move or an authored-point edit must not pass as skin.
        check(value(call, 'get_pos', mesh) == [0.,0.,0.] and
              value(call, 'mesh_point_slice', mesh, 0, 6) == POINTS, 'skin_deformation')
        samples.append(actual)
    return samples


def run_translation(args, source, expected_identity, *, start=None):
    from host.cinema4d.native_mcp import launch
    start = start or launch
    local = SimpleNamespace(**vars(args));local.input = Path(source);local.resume = None
    name = 'OmniBridge Skin '+secrets.token_hex(6)
    with start(local) as (worker, manifest, identity):
        check(identity == expected_identity, 'scenario_build_identity')
        call, doc = bind(worker, manifest, identity)
        author(call, doc, name)
        _, expected = observe(call, doc, name)
        receipt = call('save_copy', doc)
        check(receipt['value'] is True, 'scenario_save')
        artifact = receipt['artifact'];local.input = Path(artifact['path'])
    samples = None
    for _ in range(2):
        with start(local) as (worker, manifest, identity):
            check(identity == expected_identity, 'scenario_reopen_identity')
            call, doc = bind(worker, manifest, identity)
            mesh, observed = observe(call, doc, name)
            check(observed == expected, 'skin_reopen_state')
            current = deform(call, doc, mesh, observed['fps'])
            if samples is not None:
                check(current == samples, 'skin_reopen_state')
            samples = current
    return dict(scenario='skin', deformation_verified=True, fresh_process_reopen_verified=True,
                scene_sha256=artifact['sha256'], points=6, joints=2, animated_joints=1,
                frames=[0,1,2], unweighted_control_points=1,
                scope='chain_root_translation_with_unweighted_control')


def run_skin(args, source, expected_identity, *, start=None):
    from host.cinema4d.native_skin_poses import run_pose
    cases = {}
    for case in ('translation', 'rotation_blend', 'scale_blend'):
        try:
            cases[case] = (run_translation(args, source, expected_identity, start=start) if case == 'translation'
                           else run_pose(args, source, expected_identity, case, start=start))
        except Exception as exc:
            exc.acceptance_case = case
            raise
    return dict(scenario='skin', deformation_verified=True, fresh_process_reopen_verified=True,
                scene_sha256=cases['translation']['scene_sha256'], cases=cases)
