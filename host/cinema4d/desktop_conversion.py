"""Exercise native desktop conversions without replacing any authored source."""
import math


async def exercise(call, document):
    cube_paths = {}

    async def create(symbol, name, parent=None, position=None):
        owned = await call('alloc_object', document, symbol)
        node = await call('insert_object', document, owned, parent, None, False, True)
        await call('set_name', node, name, True)
        if position is not None:
            await call('set_pos', node, position)
        return node

    async def cube(name, parent, position):
        node = await create('Ocube', name, parent, position)
        row = await call('description_at', node, 'ident:PRIM_CUBE_LEN', 0)
        if row is None:
            raise RuntimeError('conversion cube dimensions missing')
        desired = dict(kind='vector', value=[80., 100., 60.])
        await call('parameter_set', node, row['path'], desired, 0)
        if await call('parameter_get', node, row['path'], 0) != desired:
            raise RuntimeError('conversion cube dimensions differ')
        cube_paths[node] = row['path']
        return node

    group = await create('Onull', 'OmniBridge Conversion Sources')
    results = await create('Onull', 'OmniBridge Conversion Results')
    primitive = await cube('Make Editable Source', group, [-220., 0., 0.])
    generator = await create('Osds', 'Current State Source', group)
    await cube('Subdivision Child', generator, [0., 0., 0.])
    join = await create('Onull', 'Join Source', group, [220., 0., 0.])
    left_points = [0., 0., 0., 80., 0., 0., 160., 0., 0.,
                   0., 80., 0., 80., 80., 0., 160., 80., 0.]
    left_faces = [0, 1, 4, 3, 1, 2, 5, 4]
    right_points = [0., 0., 0., 80., 0., 0., 80., 80., 0., 0., 80., 0.]

    async def mesh(name, points, faces, position):
        node = await call('alloc_polygon', document, len(points)//3, len(faces)//4, points, faces)
        node = await call('insert_object', document, node, join, None, False, True)
        await call('set_name', node, name, True)
        await call('set_pos', node, position)
        return node

    left = await mesh('Join Left / Split Source', left_points, left_faces, [0., 0., 0.])
    right = await mesh('Join Right', right_points, [0, 1, 2, 3], [0., 0., 100.])
    polygon_type = await call('get_type', left)

    async def geometry(node):
        points = await call('mesh_point_count', node)
        faces = await call('mesh_face_count', node)
        if not 3 <= points <= 4096 or not 1 <= faces <= 4096:
            raise RuntimeError('conversion fixture geometry bounds')
        xyz, abcd = [], []
        for start in range(0, points, 1365):
            xyz.extend(await call('mesh_point_slice', node, start, min(1365, points-start)))
        for start in range(0, faces, 1024):
            abcd.extend(await call('mesh_face_slice', node, start, min(1024, faces-start)))
        if (len(xyz) != 3*points or len(abcd) != 4*faces
                or not all(math.isfinite(v) for v in xyz)
                or not all(type(v) is int and 0 <= v < points for v in abcd)):
            raise RuntimeError('conversion geometry readback differs')
        return dict(points=xyz, faces=abcd)

    async def snapshot():
        rows, seen = [], set()

        async def walk(node, parent, depth):
            while node is not None:
                if node in seen or len(seen) >= 256 or depth > 32:
                    raise RuntimeError('conversion hierarchy bounds or duplicate')
                seen.add(node)
                if await call('up', node) != parent:
                    raise RuntimeError('conversion parent differs')
                kind = await call('get_type', node)
                row = dict(id=node, parent=parent, type=kind, name=await call('get_name', node),
                           position=await call('get_pos', node), rotation=await call('get_rot', node),
                           scale=await call('get_scale', node), matrix=await call('get_mg', node))
                if kind == polygon_type:
                    row['mesh'] = await geometry(node)
                if node in cube_paths:
                    row['dimensions'] = await call('parameter_get', node, cube_paths[node], 0)
                rows.append(row)
                await walk(await call('down', node), node, depth+1)
                node = await call('next_object', node)
        await walk(await call('first_object', document), None, 0)
        return rows

    options = dict(MDATA_CURRENTSTATETOOBJECT_INHERITANCE=False,
                   MDATA_CURRENTSTATETOOBJECT_KEEPANIMATION=False,
                   MDATA_CURRENTSTATETOOBJECT_NOGENERATE=False,
                   MDATA_CURRENTSTATETOOBJECT_LOD=1.)
    reports = {}
    cases = (('MCOMMAND_MAKEEDITABLE', primitive, 'all', [], {}),
             ('MCOMMAND_CURRENTSTATETOOBJECT', generator, 'all', [], options),
             ('MCOMMAND_JOIN', join, 'all', [], dict(MDATA_JOIN_MERGE_SELTAGS=False)),
             ('MCOMMAND_SPLIT', left, 'polygon', [1], dict(MDATA_SPLIT_KEEPPOLYGONS=True)))
    before = await snapshot()
    for command, source, mode, selected, settings in cases:
        owned = await call('modeling_command', source, command, mode, selected, settings)
        if type(owned) is not str or ':d' not in owned:
            raise RuntimeError('conversion did not return detached ownership')
        root = await call('insert_object', document, owned, results, None, False, True)
        await call('set_name', root, command + ' Result', True)
        after = await snapshot()
        original = {row['id'] for row in before}
        if [row for row in after if row['id'] in original] != before:
            raise RuntimeError('conversion changed an existing scene element')
        added = [row for row in after if row['id'] not in original]
        by_id = {row['id']: row for row in added}
        if root not in by_id or by_id[root]['parent'] != results:
            raise RuntimeError('conversion root insertion differs')
        for row in added:
            parent, visited = row['id'], set()
            while parent != root:
                if parent not in by_id or parent in visited:
                    raise RuntimeError('conversion result escaped its owned root')
                visited.add(parent);parent = by_id[parent]['parent']
        leaves = [row for row in added if 'mesh' in row]
        if not leaves:
            raise RuntimeError('conversion contains no polygon result')
        points = sum(len(row['mesh']['points'])//3 for row in leaves)
        polygons = sum(len(row['mesh']['faces'])//4 for row in leaves)
        if command == 'MCOMMAND_MAKEEDITABLE':
            xyz = leaves[0]['mesh']['points']
            if len(leaves) != 1 or any(abs(min(xyz[i::3])+bound) > 1e-7 or
                    abs(max(xyz[i::3])-bound) > 1e-7 for i, bound in enumerate((40., 50., 30.))):
                raise RuntimeError('editable cube dimensions differ')
        if command == 'MCOMMAND_CURRENTSTATETOOBJECT' and polygons <= 6:
            raise RuntimeError('subdivision result did not generate geometry')
        if command == 'MCOMMAND_JOIN' and (len(leaves) != 1 or points != 10 or polygons != 3):
            raise RuntimeError('joined geometry dimensions differ')
        if command == 'MCOMMAND_SPLIT':
            expected = sorted(tuple(left_points[3*i:3*i+3]) for i in (1, 2, 5, 4))
            if len(leaves) != 1 or polygons != 1:
                raise RuntimeError('split polygon count differs')
            data = leaves[0]['mesh'];corners = data['faces'][:4]
            if sorted(tuple(data['points'][3*i:3*i+3]) for i in corners) != expected:
                raise RuntimeError('split geometry differs from selected face')
        reports[command] = dict(root_id=root, nodes=len(added), points=points, polygons=polygons)
        before = after

    disposable = await call('modeling_command', primitive, 'MCOMMAND_MAKEEDITABLE', 'all', [], {})
    await call('free_object', document, disposable)
    if await snapshot() != before:
        raise RuntimeError('detached release changed the document')
    return dict(verified=True, scenario='conversion', conversions=reports,
                source_preservation_verified=True, result_hierarchies_verified=True,
                detached_release_verified=True, viewport_verified=False, undo_redo_verified=False)
