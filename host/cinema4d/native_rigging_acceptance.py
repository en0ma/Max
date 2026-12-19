"""Live staged-weight acceptance on a copied scene and fresh native process."""
from pathlib import Path
import secrets
from types import SimpleNamespace

from host.cinema4d.native_external_acceptance import bind, find_named, value

POINTS = 2052
PAGE = 2048


def weight_tag(call, mesh):
    tag = value(call, 'first_tag', mesh)
    # The fixture allocates a fresh polygon object with only its weight tag.
    # The native joint reader subsequently checks the actual SDK tag type.
    if tag is None or value(call, 'next_tag', tag) is not None:
        raise RuntimeError('rig fixture requires exactly one attached tag')
    return tag


def observe(call, mesh):
    tag = weight_tag(call, mesh)
    if value(call, 'joint_count', tag) != 2:
        raise RuntimeError('rig fixture joint count differs')
    result = dict(geometry=value(call, 'weight_geometry_matrix', tag), joints=[], rest=[], maps=[])
    for joint in range(2):
        obj = value(call, 'weight_joint', tag, joint)
        result['joints'].append(value(call, 'get_name', obj))
        result['rest'].append(value(call, 'joint_rest_state', tag, joint))
        page = value(call, 'joint_weight_map', tag, joint, 0, POINTS)
        if page['count'] != POINTS or page['offset'] != 0 or len(page['weights']) != POINTS:
            raise RuntimeError('rig fixture map dimensions differ')
        # Cross-check the map projection with separate individual-weight calls.
        for point in (0, PAGE - 1, POINTS - 1):
            if value(call, 'joint_weight', tag, joint, point) != page['weights'][point]:
                raise RuntimeError('rig fixture independent weight differs')
        result['maps'].append(page['weights'])
    return result


def exercise(call, doc, name):
    coordinates = [float(v) for p in range(POINTS)
                   for v in ((p % 3 == 1), 3 * (p // 3) + (p % 3 == 2), 0)]
    faces = [v for p in range(0, POINTS, 3) for v in (p, p + 1, p + 2, p + 2)]
    owned = value(call, 'alloc_polygon', doc, POINTS, POINTS // 3, coordinates, faces)
    mesh = value(call, 'insert_object', doc, owned, None, None, False, True)
    call('set_name', mesh, name, True)
    joints = []
    for i in range(2):
        joint = value(call, 'insert_object', doc, value(call, 'alloc_object', doc, 'Ojoint'),
                      None, None, False, True)
        call('set_name', joint, name + ' joint ' + str(i), True)
        joints.append(joint)
    value(call, 'insert_tag', mesh, value(call, 'alloc_tag', doc, 'Tweights'), None)
    for i, joint in enumerate(joints):
        if value(call, 'add_joint', weight_tag(call, mesh), joint) != i:
            raise RuntimeError('rig fixture joint insertion differs')
    before = observe(call, mesh)
    expected = [.25, .75]
    tag = weight_tag(call, mesh)
    # Keep this lease until the final page publishes. Interleaved operations
    # intentionally cancel native staging, so do not reacquire between pages.
    for joint in range(2):
        for offset in range(0, POINTS, PAGE):
            count = min(PAGE, POINTS - offset)
            request = dict(joints=joints, total_points=POINTS, joint_index=joint,
                           offset=offset, before=before['maps'][joint][offset:offset + count],
                           after=[expected[joint]] * count)
            published = value(call, 'set_joint_weight_maps', tag, request)
            final = joint == 1 and offset + count == POINTS
            if published is not final:
                raise RuntimeError('rig fixture upload publication boundary differs')
    after = observe(call, mesh)
    if (after['geometry'] != before['geometry'] or after['rest'] != before['rest']
            or after['joints'] != before['joints']
            or after['maps'] != [[w] * POINTS for w in expected]):
        raise RuntimeError('rig fixture upload changed preserved state or wrong weights')
    return after


def run_rigging(args, source, expected_identity, *, start=None):
    from host.cinema4d.native_mcp import launch
    start = start or launch
    local = SimpleNamespace(**vars(args))
    local.input, local.resume = Path(source), None
    name = 'OmniBridge rig ' + secrets.token_hex(6)
    with start(local) as (worker, manifest, identity):
        if identity != expected_identity:
            raise RuntimeError('rig fixture native build mismatch')
        call, doc = bind(worker, manifest, identity)
        expected = exercise(call, doc, name)
        receipt = call('save_copy', doc)
        if receipt['value'] is not True:
            raise RuntimeError('rig fixture save failed')
        artifact = receipt['artifact']
        local.input = Path(artifact['path'])
    with start(local) as (worker, manifest, identity):
        if identity != expected_identity:
            raise RuntimeError('rig fixture reopened native build mismatch')
        call, doc = bind(worker, manifest, identity)
        if observe(call, find_named(call, doc, name)) != expected:
            raise RuntimeError('rig fixture fresh-process persistence differs')
    return dict(staged_maps_verified=True, fresh_process_reopen_verified=True,
                points=POINTS, joints=2, scene_sha256=artifact['sha256'])
