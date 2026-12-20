"""A bounded bell recipe using canonical geometry, parameter and curve calls.

Geometry is authored here as ordinary input data. All C4D allocation, edits,
key insertion, curve evaluation and save/reload happen in the native plugin.
"""
import math
from fractions import Fraction

PROFILE = ((18., 0.), (22., -8.), (34., -20.), (42., -40.),
           (52., -70.), (70., -100.), (80., -112.), (82., -120.),
           (72., -120.), (70., -112.), (60., -100.), (43., -70.),
           (32., -40.), (24., -24.), (10., -24.), (10., -8.))
SEGMENTS = 48
BELL_ANGLES = (0., -.3, .3, -.22, .22, -.14, .14, -.06, 0.)
CLAPPER_ANGLES = (0., .6, -.6, .45, -.45, .3, -.3, .15, 0.)


def shell(segments=SEGMENTS):
    if type(segments) is not int or not 12 <= segments <= 128:
        raise ValueError('bell radial segments')
    points = [coordinate for radius, y in PROFILE for j in range(segments)
              for coordinate in (radius * math.cos(2 * math.pi * j / segments), y,
                                 radius * math.sin(2 * math.pi * j / segments))]
    faces = []
    for ring in range(len(PROFILE)):
        following = (ring + 1) % len(PROFILE)
        for j in range(segments):
            k = (j + 1) % segments
            faces.extend((ring * segments + j, ring * segments + k,
                          following * segments + k, following * segments + j))
    return points, faces


async def exercise(call, document):
    fps = await call('get_fps', document)
    minimum = await call('get_min_time', document)
    maximum = await call('get_max_time', document)
    if type(fps) is not int or not 1 <= fps <= 240:
        raise RuntimeError('bell requires a supported document FPS')
    start = math.ceil(minimum * fps - 1e-8)
    end = math.floor(maximum * fps + 1e-8)
    step = min(8, (end - start) // 8)
    if start < 0 or step < 1:
        raise RuntimeError('bell requires at least eight timeline frames')
    frames = [start + step * i for i in range(9)]
    if abs(await call('get_time', document) - start / fps) > 1e-8:
        raise RuntimeError('move the timeline to its first frame before binding the bell session')

    async def object_(symbol, name, parent=None, position=None):
        owned = await call('alloc_object', document, symbol)
        node = await call('insert_object', document, owned, parent, None, False, True)
        await call('set_name', node, name, True)
        if position is not None:
            await call('set_pos', node, position)
        return node

    async def property_(node, identifier, kind, desired):
        row = await call('description_at', node, 'ident:' + identifier, 0)
        if row is None:
            raise RuntimeError('bell property missing: ' + identifier)
        await call('parameter_set', node, row['path'], dict(kind=kind, value=desired), 0)
        observed = await call('parameter_get', node, row['path'], 0)
        if observed != dict(kind=kind, value=desired):
            raise RuntimeError('bell property differs: ' + identifier)
        return row['path']

    async def fresh_tag(node, tag_type):
        tag = await call('first_tag', node)
        seen, found = set(), None
        while tag is not None:
            if tag in seen or len(seen) >= 256:
                raise RuntimeError('bell tag traversal')
            seen.add(tag)
            if await call('get_type', tag) == tag_type:
                if found is not None:
                    raise RuntimeError('bell ambiguous texture tag')
                found = tag
            tag = await call('next_tag', tag)
        if found is None:
            raise RuntimeError('bell texture tag missing')
        return found

    root = await object_('Onull', 'OmniBridge Bell')
    swing = await object_('Onull', 'Bell Swing', root)
    points, faces = shell()
    owned = await call('alloc_polygon', document, len(points) // 3, len(faces) // 4, points, faces)
    body = await call('insert_object', document, owned, swing, None, False, True)
    await call('set_name', body, 'Hollow Bell Body', True)
    if (await call('mesh_point_count', body) != len(points) // 3
            or await call('mesh_face_count', body) != len(faces) // 4):
        raise RuntimeError('bell mesh dimensions differ')
    # Read every native point and face back, not only a sample or counts.
    actual_points = await call('mesh_point_slice', body, 0, len(points) // 3)
    actual_faces = await call('mesh_face_slice', body, 0, len(faces) // 4)
    if (len(actual_points) != len(points) or any(abs(a-b) > 1e-9 for a, b in zip(actual_points, points))
            or actual_faces != faces):
        raise RuntimeError('bell mesh native readback differs')
    phong = await call('alloc_tag', document, 'Tphong')
    await call('insert_tag', body, phong, None)
    hanger = await object_('Otorus', 'Bell Hanger', swing, [0., 18., 0.])
    await property_(hanger, 'PRIM_TORUS_OUTERRAD', 'real', 18.)
    await property_(hanger, 'PRIM_TORUS_INNERRAD', 'real', 3.)
    await call('set_rot', hanger, [0., math.pi / 2, 0.])
    clapper = await object_('Onull', 'Clapper Swing', swing, [0., -22., 0.])
    rod = await object_('Ocylinder', 'Clapper Rod', clapper, [0., -36., 0.])
    await property_(rod, 'PRIM_CYLINDER_RADIUS', 'real', 3.)
    await property_(rod, 'PRIM_CYLINDER_HEIGHT', 'real', 72.)
    ball = await object_('Osphere', 'Clapper Ball', clapper, [0., -82., 0.])
    await property_(ball, 'PRIM_SPHERE_RAD', 'real', 11.)
    material = await call('alloc_material', document, 'Mmaterial')
    material = await call('insert_material', document, material, None, False)
    await call('set_name', material, 'Bell Brass', True)
    prior = await call('material_channel', material, 'CHANNEL_COLOR')
    if not prior:
        await call('set_material_channel', material, 'CHANNEL_COLOR', prior, True)
    await property_(material, 'MATERIAL_COLOR_COLOR', 'vector', [.625, .375, .125])
    for node in (body, hanger, rod, ball):
        tag = await call('alloc_tag', document, 'Ttexture')
        tag = await call('insert_tag', node, tag, None)
        kind = await call('get_type', tag)
        prior = await call('texture_material', tag)
        await call('set_texture_material', tag, prior, material)
        if await call('texture_material', await fresh_tag(node, kind)) != material:
            raise RuntimeError('bell brass assignment differs')

    async def track_(node, angles):
        row = await call('description_at', node, 'ident:ID_BASEOBJECT_REL_ROTATION', 0)
        if row is None:
            raise RuntimeError('bell rotation description missing')
        owned = await call('alloc_track', node, dict(path=row['path'], component='z'))
        lease = await call('insert_track', node, owned)
        description = await call('track_description', lease)

        async def reacquire():
            current = await call('first_track', node)
            seen = set()
            while current is not None:
                if current in seen or len(seen) >= 128:
                    raise RuntimeError('bell track traversal')
                seen.add(current)
                if await call('track_description', current) == description:
                    return current
                current = await call('next_track', current)
            raise RuntimeError('bell rotation track missing')

        for frame, value in zip(frames, angles):
            lease = await reacquire()
            actual = await call('track_add_key', lease, frame, dict(value=value, interpolation='LINEAR'))
            if abs(actual - value) > 1e-10:
                raise RuntimeError('bell inserted key differs')
        lease = await reacquire()
        page = await call('track_curve', lease, 0, 128)
        if page['count'] != 9 or len(page['keys']) != 9:
            raise RuntimeError('bell key count differs')
        for frame, target, key in zip(frames, angles, page['keys']):
            at = key['time']
            if (Fraction(at['numerator'], at['denominator']) != Fraction(frame, fps)
                    or abs(key['value'] - target) > 1e-10 or key['interpolation'] != 'LINEAR'):
                raise RuntimeError('bell authored key differs')
        for index in range(8):
            time = (frames[index] + frames[index+1]) / (2 * fps)
            expected = (angles[index] + angles[index+1]) / 2
            if abs(await call('curve_value', lease, time) - expected) > 1e-8:
                raise RuntimeError('bell native curve evaluation differs')
        return 9

    keys = await track_(swing, BELL_ANGLES)
    keys += await track_(clapper, CLAPPER_ANGLES)
    return dict(verified=True, bell_id=root, body_id=body, points=len(points)//3,
                polygons=len(faces)//4, keys=keys, frames=frames, fps=fps,
                mesh_readback_verified=True, curve_evaluation_verified=True,
                brass_assignment_verified=True, timeline_playback_verified=False,
                motion='authored_linear_keys', material='brass_colored_standard')
