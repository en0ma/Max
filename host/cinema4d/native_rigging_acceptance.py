"""Live staged-weight acceptance on a copied scene and fresh native process."""
from pathlib import Path
import math
import struct
import secrets
from types import SimpleNamespace

from host.cinema4d.native_external_acceptance import bind, find_named, value
from host.cinema4d.acceptance_diagnostics import AcceptanceFailure

POINTS = 2052
PAGE = 2048
TWEIGHTS = 1019365
WEIGHT_QUANTUM = 1.0 / 65535.0
WEIGHT_TOLERANCE = WEIGHT_QUANTUM + 2.0 ** -23


def weight_matches(authored, observed):
    return (math.isfinite(authored) and 0 <= authored <= 1
            and math.isfinite(observed) and 0 <= observed <= 1
            and abs(authored - observed) <= WEIGHT_TOLERANCE)


def float32(value):
    return struct.unpack('<f', struct.pack('<f', value))[0]


def weight_tag(call, mesh):
    tag = value(call, 'first_tag', mesh)
    # Polygon objects also own hidden point/polygon storage tags. Walk all
    # attached tags and select the single CAWeightTag by its native SDK type.
    found, seen = None, set()
    while tag is not None:
        if tag in seen or len(seen) >= 256:
            raise AcceptanceFailure('rig_tag_search', 'rig fixture tag traversal bounds or cycle')
        seen.add(tag)
        if value(call, 'get_type', tag) == TWEIGHTS:
            if found is not None:
                raise AcceptanceFailure('rig_tag_search', 'rig fixture has duplicate weight tags')
            found = tag
        tag = value(call, 'next_tag', tag)
    if found is None:
        raise AcceptanceFailure('rig_tag_search', 'rig fixture weight tag missing')
    return found


def observe(call, mesh):
    tag = weight_tag(call, mesh)
    if value(call, 'joint_count', tag) != 2:
        raise AcceptanceFailure('rig_joint_count', 'rig fixture joint count differs')
    result = dict(geometry=value(call, 'weight_geometry_matrix', tag), joints=[], rest=[], maps=[])
    for joint in range(2):
        obj = value(call, 'weight_joint', tag, joint)
        result['joints'].append(value(call, 'get_name', obj))
        result['rest'].append(value(call, 'joint_rest_state', tag, joint))
        page = value(call, 'joint_weight_map', tag, joint, 0, POINTS)
        if page['count'] != POINTS or page['offset'] != 0 or len(page['weights']) != POINTS:
            raise AcceptanceFailure('rig_map_dimensions', 'rig fixture map dimensions differ')
        # Cross-check the map projection with separate individual-weight calls.
        for point in (0, PAGE - 1, POINTS - 1):
            # Bulk maps are Float32; the separate SDK GetWeight result is Float64.
            if float32(value(call, 'joint_weight', tag, joint, point)) != page['weights'][point]:
                raise AcceptanceFailure('rig_weight_crosscheck', 'rig fixture independent weight differs')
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
            raise AcceptanceFailure('rig_joint_insertion', 'rig fixture joint insertion differs')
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
                raise AcceptanceFailure('rig_upload_boundary', 'rig fixture upload publication boundary differs')
    after = observe(call, mesh)
    if (after['geometry'] != before['geometry'] or after['rest'] != before['rest']
            or after['joints'] != before['joints']
            or any(not weight_matches(target, observed)
                   for target, values in zip(expected, after['maps']) for observed in values)):
        raise AcceptanceFailure('rig_preserved_state', 'rig fixture upload changed preserved state or wrong weights')
    return after


def run_rigging(args, source, expected_identity, *, start=None):
    from host.cinema4d.native_mcp import launch
    start = start or launch
    local = SimpleNamespace(**vars(args))
    local.input, local.resume = Path(source), None
    name = 'OmniBridge rig ' + secrets.token_hex(6)
    with start(local) as (worker, manifest, identity):
        if identity != expected_identity:
            raise AcceptanceFailure('rig_build_identity', 'rig fixture native build mismatch')
        call, doc = bind(worker, manifest, identity)
        expected = exercise(call, doc, name)
        receipt = call('save_copy', doc)
        if receipt['value'] is not True:
            raise AcceptanceFailure('rig_save', 'rig fixture save failed')
        artifact = receipt['artifact']
        local.input = Path(artifact['path'])
    with start(local) as (worker, manifest, identity):
        if identity != expected_identity:
            raise AcceptanceFailure('rig_reopen_identity', 'rig fixture reopened native build mismatch')
        call, doc = bind(worker, manifest, identity)
        if observe(call, find_named(call, doc, name)) != expected:
            raise AcceptanceFailure('rig_reopen_state', 'rig fixture fresh-process persistence differs')
    return dict(staged_maps_verified=True, fresh_process_reopen_verified=True,
                points=POINTS, joints=2, scene_sha256=artifact['sha256'],
                weight_precision='uint16_bins_float32_projection', weight_quantum=WEIGHT_QUANTUM,
                max_weight_error=max(abs(target - observed)
                    for target, values in zip((.25, .75), expected['maps']) for observed in values))
