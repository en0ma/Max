"""Desktop modeling acceptance composed from existing canonical SDK calls."""
import math


async def exercise(call, document):
    points = [float(v) for y in range(4) for x in range(4) for v in (100*x, 100*y, 0)]
    faces = [v for y in range(3) for x in range(3)
             for v in (4*y+x, 4*y+x+1, 4*y+x+5, 4*y+x+4)]
    owned = await call('alloc_polygon', document, 16, 9, points, faces)
    mesh = await call('insert_object', document, owned, None, None, False, True)
    await call('set_name', mesh, 'OmniBridge Modeled Panel', True)
    selected = await call('modeling_command', mesh, 'MCOMMAND_SELECTALL', 'polygon', [], {})
    if selected != list(range(9)):
        raise RuntimeError('desktop polygon selection differs')
    page = await call('mesh_selection_slice', mesh, 'polygon', 0, 32)
    if page != dict(count=9, indices=list(range(9))):
        raise RuntimeError('desktop selected polygon readback differs')
    await call('modeling_command', mesh, 'MCOMMAND_DESELECTALL', 'polygon', [], {})
    if await call('mesh_point_write', mesh, 0, [0., 0., 5.]) is not True:
        raise RuntimeError('desktop point edit rejected')
    if await call('mesh_point_slice', mesh, 0, 1) != [0., 0., 5.]:
        raise RuntimeError('desktop point edit differs')
    settings = dict(MDATA_EXTRUDE_OFFSET=15., MDATA_EXTRUDE_VARIANCE=0.,
                    MDATA_EXTRUDE_SUBDIVISION=0., MDATA_EXTRUDE_CREATENGONS=False,
                    MDATA_EXTRUDE_PRESERVEGROUPS=True, MDATA_EXTRUDE_CREATECAPS=False,
                    MDATA_EXTRUDE_ANGLE=math.pi, MDATA_EXTRUDE_BEVEL=0.,
                    MDATA_EXTRUDE_BEVEL_VARIANCE=0.)
    await call('modeling_description', document, 'ID_MODELING_EXTRUDE_TOOL')
    if await call('modeling_command', mesh, 'ID_MODELING_EXTRUDE_TOOL', 'polygon', [4], settings) is not True:
        raise RuntimeError('desktop extrusion rejected')
    count = await call('mesh_face_count', mesh)
    if not 9 < count <= 512:
        raise RuntimeError('desktop extrusion did not grow the mesh')
    if await call('modeling_command', mesh, 'MCOMMAND_TRIANGULATE', 'all', [], {}) is not True:
        raise RuntimeError('desktop triangulation rejected')
    count = await call('mesh_face_count', mesh)
    if not 9 < count <= 1024:
        raise RuntimeError('desktop triangle count')
    triangles = await call('mesh_face_slice', mesh, 0, count)
    if len(triangles) != 4*count or any(triangles[i+2] != triangles[i+3] for i in range(0, len(triangles), 4)):
        raise RuntimeError('desktop native triangle readback differs')
    if await call('mesh_project_uv', mesh, 'TEXTURETAG_PROJECTION_FLAT', [0., 0., 0.],
                  [0., 0., 0.], [200., 200., 200.]) is not True:
        raise RuntimeError('desktop UV projection rejected')
    uv = await call('mesh_uv_slice', mesh, 0, 1)
    if len(uv) != 12 or not all(math.isfinite(x) for x in uv):
        raise RuntimeError('desktop UV corners missing')
    desired = uv[:];desired[0] += .125
    if await call('mesh_uv_write', mesh, 0, desired) is not True:
        raise RuntimeError('desktop UV edit rejected')
    actual = await call('mesh_uv_slice', mesh, 0, 1)
    if len(actual) != 12 or any(abs(a-b) > 1e-7 for a, b in zip(actual, desired)):
        raise RuntimeError('desktop UV edit differs')
    spline_points = [0., 0., 0., 30., 10., 0., 60., -10., 0., 90., 0., 0.]
    spline = await call('alloc_spline', document, spline_points, 'LINEAR')
    spline = await call('insert_object', document, spline, None, None, False, True)
    await call('set_name', spline, 'OmniBridge Reversed Spline', True)
    if await call('modeling_command', spline, 'MCOMMAND_SPLINE_REVERSE', 'all', [], {}) is not True:
        raise RuntimeError('desktop spline reverse rejected')
    reverse = [v for i in (9, 6, 3, 0) for v in spline_points[i:i+3]]
    if await call('mesh_point_slice', spline, 0, 4) != reverse:
        raise RuntimeError('desktop spline reversal differs')
    return dict(verified=True, scenario='modeling', mesh_id=mesh, spline_id=spline,
                polygons=count, selection_verified=True, point_edit_verified=True,
                extrusion_verified=True, triangulation_verified=True,
                uv_edit_verified=True, spline_order_verified=True,
                viewport_verified=False, undo_redo_verified=False)
