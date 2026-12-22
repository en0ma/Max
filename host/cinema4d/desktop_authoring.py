"""Bounded live authoring scenario through discovered canonical native calls."""

async def exercise(call, document, group, cube):
    checks = []

    async def parameter(receiver, identifier, kind, desired):
        description = await call('description_at', receiver, 'ident:' + identifier, 0)
        if description is None:
            raise RuntimeError('desktop authoring description missing: ' + identifier)
        path = description['path']
        before = await call('parameter_get', receiver, path, 0)
        if before['kind'] != kind:
            raise RuntimeError('desktop authoring parameter type: ' + identifier)
        await call('parameter_set', receiver, path, dict(kind=kind, value=desired), 0)
        actual = await call('parameter_get', receiver, path, 0)
        if actual != dict(kind=kind, value=desired):
            raise RuntimeError('desktop authoring parameter readback: ' + identifier)
        checks.append(identifier)

    async def object_(symbol, name, position):
        owned = await call('alloc_object', document, symbol)
        attached = await call('insert_object', document, owned, group, None, False, True)
        await call('set_name', attached, name, True)
        await call('set_pos', attached, position)
        return attached

    await parameter(cube, 'PRIM_CUBE_LEN', 'vector', [160., 120., 80.])
    sphere = await object_('Osphere', 'OmniBridge Live Sphere', [160., 100., 0.])
    await parameter(sphere, 'PRIM_SPHERE_RAD', 'real', 60.)
    light = await object_('Olight', 'OmniBridge Live Light', [0., 300., -300.])
    await parameter(light, 'LIGHT_BRIGHTNESS', 'real', .625)
    camera = await object_('Ocamera', 'OmniBridge Live Camera', [0., 200., -600.])
    await parameter(camera, 'CAMERA_FOCUS', 'real', 50.)
    material = await call('alloc_material', document, 'Mmaterial')
    material = await call('insert_material', document, material, None, False)
    await call('set_name', material, 'OmniBridge Live Material', True)
    prior = await call('material_channel', material, 'CHANNEL_COLOR')
    if not prior:
        await call('set_material_channel', material, 'CHANNEL_COLOR', prior, True)
    if await call('material_channel', material, 'CHANNEL_COLOR') is not True:
        raise RuntimeError('desktop authoring material color channel')
    await parameter(material, 'MATERIAL_COLOR_COLOR', 'vector', [.125, .5, .75])
    tag = await call('alloc_tag', document, 'Ttexture')
    tag = await call('insert_tag', cube, tag, None)
    tag_type = await call('get_type', tag)
    prior = await call('texture_material', tag)
    await call('set_texture_material', tag, prior, material)
    # Mutations revoke borrowed tag leases. Rewalk current membership.
    tag = await call('first_tag', cube)
    found, seen = None, set()
    while tag is not None:
        if tag in seen or len(seen) >= 256:
            raise RuntimeError('desktop authoring tag traversal')
        seen.add(tag)
        if await call('get_type', tag) == tag_type:
            if found is not None:
                raise RuntimeError('desktop authoring ambiguous material assignment')
            found = tag
        tag = await call('next_tag', tag)
    if found is None or await call('texture_material', found) != material:
        raise RuntimeError('desktop authoring material assignment readback')
    return dict(verified=True, parameters=checks, material_id=material,
                assignment_verified=True, document_saved=False)
