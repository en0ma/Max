"""Author and independently inspect a two-joint Skin rig before desktop clone-save."""
from host.cinema4d.desktop_rigging import check, close, object_
from host.cinema4d.native_skin_acceptance import POINTS, FACES, IDENTITY
from host.cinema4d.native_rigging_acceptance import TWEIGHTS, weight_matches

MAPS = [[0., 1., .25, .75, 0., 0.], [0., 0., .75, .25, 1., 1.]]


async def weight_tag(call, mesh):
    current = await call('first_tag', mesh)
    seen = set()
    found = None
    while current is not None:
        check(current not in seen and len(seen) < 256, 'invalid desktop tag chain')
        seen.add(current)
        if await call('get_type', current) == TWEIGHTS:
            check(found is None, 'ambiguous desktop weight tag')
            found = current
        current = await call('next_tag', current)
    check(found is not None, 'missing desktop weight tag')
    return found


async def exercise(call, doc):
    check(await call('first_object', doc) is None and await call('get_time', doc) == 0.,
          'desktop Skin smoke requires a new empty document at frame zero')
    detached = await call('alloc_polygon', doc, 6, 2, POINTS, FACES)
    mesh = await call('insert_object', doc, detached, None, None, False, True)
    await call('set_name', mesh, 'OmniBridge Skin Mesh', True)
    root = await object_(call, doc, 'OmniBridge Skin Root', 'Ojoint')
    tip = await object_(call, doc, 'OmniBridge Skin Tip', 'Ojoint', root, [0., 100., 0.])
    joints = [root, tip]
    skin = await object_(call, doc, 'OmniBridge Skin', 'Oskin', mesh)
    await call('insert_tag', mesh, await call('alloc_tag', doc, 'Tweights'), None)
    for i, joint in enumerate(joints):
        check(await call('add_joint', await weight_tag(call, mesh), joint) == i, 'joint insertion order')
    geometry = await call('weight_geometry_matrix', await weight_tag(call, mesh))
    if geometry != IDENTITY:
        await call('set_weight_geometry_matrix', await weight_tag(call, mesh), geometry, IDENTITY)
    check(await call('set_bind_pose', await weight_tag(call, mesh), False) is True, 'desktop bind pose')
    tag = await weight_tag(call, mesh)
    rest = []
    pages = []
    for i, joint in enumerate(joints):
        state = await call('joint_rest_state', tag, i)
        check(len(state) == 49 and state[-1] >= 0 and close(state[24:36], await call('get_mg', joint)),
              'desktop bind matrix')
        rest.append(state)
        page = await call('joint_weight_map', tag, i, 0, 6)
        check(page['count'] == 6 and page['offset'] == 0 and len(page['weights']) == 6, 'desktop map size')
        pages.append(page['weights'])
    # The tag lease stays live until the final page commits the complete map.
    for i in range(2):
        request = dict(joints=joints, total_points=6, joint_index=i, offset=0, before=pages[i], after=MAPS[i])
        check(await call('set_joint_weight_maps', tag, request) is (i == 1), 'desktop map publication')
    tag = await weight_tag(call, mesh)
    check(await call('up', skin) == mesh and await call('up', tip) == root and
          await call('joint_count', tag) == 2 and await call('weight_geometry_matrix', tag) == IDENTITY,
          'desktop Skin ownership')
    for i, joint in enumerate(joints):
        check(await call('weight_joint', tag, i) == joint and await call('joint_rest_state', tag, i) == rest[i],
              'desktop joint or rest state changed')
        page = await call('joint_weight_map', tag, i, 0, 6)
        check(page['count'] == 6 and page['offset'] == 0 and len(page['weights']) == 6, 'desktop map readback')
        for point, observed in enumerate(page['weights']):
            check(weight_matches(MAPS[i][point], observed) and
                  weight_matches(observed, await call('joint_weight', tag, i, point)), 'desktop weight mismatch')
    check(await call('mesh_point_slice', mesh, 0, 6) == POINTS and await call('mesh_face_slice', mesh, 0, 2) == FACES,
          'desktop Skin geometry changed')
    return dict(verified=True, joints=2, points=6, weights_checked=12, bind_verified=True,
                deformation_verified=False, undo_redo_verified=False)
