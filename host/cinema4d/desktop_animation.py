"""Exercise guarded numeric key replacement, movement and deletion on desktop."""
from copy import deepcopy
from fractions import Fraction


async def exercise(call, document):
    fps = await call('get_fps', document)
    if (type(fps) is not int or not 1 <= fps <= 240
            or await call('get_time', document) != 0.
            or await call('get_min_time', document) > 0.
            or await call('get_max_time', document) < 24/fps):
        raise RuntimeError('animation smoke requires a stopped timeline at zero with at least 24 frames')
    node = await call('alloc_object', document, 'Onull')
    node = await call('insert_object', document, node, None, None, False, True)
    await call('set_name', node, 'OmniBridge Edited Animation', True)
    row = await call('description_at', node, 'ident:ID_BASEOBJECT_REL_ROTATION', 0)
    if row is None:
        raise RuntimeError('desktop animation rotation description missing')
    owned = await call('alloc_track', node, dict(path=row['path'], component='z'))
    track = await call('insert_track', node, owned)
    description = await call('track_description', track)

    async def fresh():
        track = await call('first_track', node)
        if track is None or await call('track_description', track) != description:
            raise RuntimeError('desktop animation track missing')
        return track

    async def keys():
        page = await call('track_curve', await fresh(), 0, 16)
        if page['count'] != len(page['keys']):
            raise RuntimeError('desktop animation truncated curve')
        return page['keys']

    for frame, value in ((0, 0.), (12, .5), (24, 0.)):
        await call('track_add_key', await fresh(), frame, dict(value=value, interpolation='LINEAR'))
    initial = await keys()
    if len(initial) != 3:
        raise RuntimeError('desktop animation initial keys differ')
    before = initial[1];after = deepcopy(before);after['value'] = .75
    receipt = await call('track_set_key', await fresh(), before, after)
    if receipt != dict(before=before, after=after) or (await keys()) != [initial[0], after, initial[2]]:
        raise RuntimeError('desktop animation replacement differs')
    at = Fraction(15, fps)
    destination = dict(numerator=at.numerator, denominator=at.denominator)
    moved = deepcopy(after);moved['time'] = destination
    receipt = await call('track_move_key', await fresh(), after, destination)
    if receipt != dict(before=after, after=moved) or (await keys()) != [initial[0], moved, initial[2]]:
        raise RuntimeError('desktop animation move differs')
    if await call('track_delete_key', await fresh(), moved) is not True:
        raise RuntimeError('desktop animation deletion rejected')
    if await keys() != [initial[0], initial[2]]:
        raise RuntimeError('desktop animation deletion differs')
    if abs(await call('curve_value', await fresh(), 12/fps)) > 1e-8:
        raise RuntimeError('desktop animation final curve differs')
    return dict(verified=True, scenario='animation', object_id=node, keys=2,
                replacement_verified=True, move_verified=True, deletion_verified=True,
                curve_evaluation_verified=True, timeline_playback_verified=False,
                undo_redo_verified=False)
