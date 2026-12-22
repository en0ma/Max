"""Optional live field-tree and multipass tests on isolated scene copies."""
from pathlib import Path
import secrets
from types import SimpleNamespace

from host.cinema4d.native_external_acceptance import bind, find_named, value
from host.cinema4d.acceptance_diagnostics import AcceptanceFailure


def field_path(call, owner):
    row = value(call, 'description_at', owner, 'ident:FIELDS', 0)
    if row is None:
        raise RuntimeError('prepared Plain Effector has no visible FIELDS description')
    return row['path']


def fields(call, owner, path):
    page = value(call, 'field_layers', owner, path, 0, 128)
    if page['offset'] != 0 or page['count'] != len(page['layers']) or page['count'] > 128:
        raise RuntimeError('field fixture requires a complete tree')
    return page


def exercise_fields(call, doc, name):
    owner = value(call, 'insert_object', doc, value(call, 'alloc_object', doc, 'Omgplain'),
                  None, None, False, True)
    call('set_name', owner, name, True)
    path = field_path(call, owner)
    page = fields(call, owner, path)
    if page['count'] != 0:
        raise RuntimeError('fresh Plain Effector field list must be empty')
    call('append_field_folder', owner, path, page)
    call('append_field_solid_layer', owner, path, dict(parent=0, prior=fields(call, owner, path)))
    page = fields(call, owner, path)
    if page['count'] != 2 or page['layers'][1]['parent'] != 0:
        raise RuntimeError('field fixture nested insertion differs')
    strength = .25 if page['layers'][1]['strength'] != .25 else .5
    call('set_field_strength', owner, path, 1, page, strength)
    call('set_field_blend', owner, path, 1, fields(call, owner, path), 'multiply')
    retained = fields(call, owner, path)
    if (retained['layers'][1]['strength'] != strength
            or retained['layers'][1]['blending_mode'] == page['layers'][1]['blending_mode']):
        raise RuntimeError('field fixture strength or blend edit differs')
    call('append_field_solid_layer', owner, path, retained)
    page = fields(call, owner, path)
    if page['count'] != 3 or page['layers'][2]['parent'] is not None:
        raise RuntimeError('field fixture root insertion differs')
    call('field_move_before', owner, path, 2, page, 1)
    page = fields(call, owner, path)
    if page['count'] != 3 or [r['parent'] for r in page['layers']] != [None, 0, 0]:
        raise RuntimeError('field fixture cross-branch move differs')
    call('free_field_subtree', owner, path, 1, page)
    if fields(call, owner, path) != retained:
        raise RuntimeError('field fixture removal altered retained layers')
    # Remove a whole temporary nested subtree and protect the first branch.
    call('append_field_folder', owner, path, retained)
    call('append_field_solid_layer', owner, path, dict(parent=2, prior=fields(call, owner, path)))
    call('free_field_subtree', owner, path, 2, fields(call, owner, path))
    if fields(call, owner, path) != retained:
        raise RuntimeError('field fixture subtree removal altered retained layers')
    return retained


def render_tree(call, doc):
    root = value(call, 'active_render_data', doc)
    result, seen = [], set()
    def walk(node, prefix):
        sibling = 0
        while node is not None:
            if node in seen or len(seen) >= 256 or len(prefix) >= 32:
                raise AcceptanceFailure('render_tree_bounds', 'render fixture hierarchy bounds or cycle')
            seen.add(node)
            # The pass type need not appear in the visible description.
            # The native owner resolves this single reviewed DescID, read-only.
            kind = value(call, 'parameter_get', node, 'MULTIPASSOBJECT_TYPE', 0)
            if kind['kind'] != 'int32':
                raise AcceptanceFailure('render_pass_kind', 'render fixture pass kind is not an integer')
            path = [*prefix, sibling]
            result.append(dict(path=path, kind=kind['value']))
            walk(value(call, 'multipass_child', node), path)
            node = value(call, 'next_multipass', node)
            sibling += 1
    walk(value(call, 'first_multipass', root), [])
    return result


def exercise_render(call, doc):
    root = value(call, 'active_render_data', doc)
    before = render_tree(call, doc)
    folder = value(call, 'insert_multipass', root, 'VPBUFFER_REFLECTION_FOLDER')
    layer = value(call, 'insert_multipass_child', folder, 'VPBUFFER_REFLECTION_LAYER')
    after = render_tree(call, doc)
    index = sum(len(row['path']) == 1 for row in before)
    if (after[:-2] != before or len(after) != len(before) + 2
            or [row['path'] for row in after[-2:]] != [[index], [index, 0]]):
        raise AcceptanceFailure('render_nested_insertion', 'render fixture nested insertion changed unrelated outputs')
    call('free_multipass', layer)
    call('free_multipass', folder)
    if render_tree(call, doc) != before:
        raise AcceptanceFailure('render_lifo_removal', 'render fixture LIFO removal changed unrelated outputs')
    for family in ('REFLECTION', 'SPECULAR'):
        folder = value(call, 'insert_multipass', root, 'VPBUFFER_' + family + '_FOLDER')
        value(call, 'insert_multipass_child', folder, 'VPBUFFER_' + family + '_LAYER')
    after = render_tree(call, doc)
    if (after[:-4] != before or len(after) != len(before) + 4
            or [row['path'] for row in after[-4:]] != [[index], [index, 0], [index + 1], [index + 1, 0]]):
        raise AcceptanceFailure('render_persistent_hierarchy', 'render fixture persistent hierarchy differs')
    return after


def blend_state(call, doc, expected):
    root = value(call, 'active_render_data', doc)
    node = value(call, 'first_multipass', root)
    for _ in range(256):
        if node is None:
            break
        following = value(call, 'next_multipass', node)
        if following is None:
            channels = tuple(value(call, 'blend_channel', node, 'MULTIPASSOBJECT_' + key)
                             for key in ('DIFFUSE', 'SHADOW'))
            if all(type(v) is bool for v in channels) and channels == expected:
                return node
            break
        node = following
    raise AcceptanceFailure('render_blend_channels', 'unexpected Blend channel state')


def run_scenario(args, source, expected_identity, scenario, *, start=None):
    from host.cinema4d.native_mcp import launch
    if scenario not in ('fields', 'render'):
        raise ValueError('unsupported native scenario')
    start = start or launch
    local = SimpleNamespace(**vars(args))
    local.input, local.resume = Path(source), None
    name = 'OmniBridge fields ' + secrets.token_hex(6)
    with start(local) as (worker, manifest, identity):
        if identity != expected_identity:
            raise AcceptanceFailure('scenario_build_identity', 'field/render native build mismatch')
        call, doc = bind(worker, manifest, identity)
        expected = exercise_fields(call, doc, name) if scenario == 'fields' else exercise_render(call, doc)
        if scenario == 'render':
            for symbol in ('MAT_NORMAL', 'MAT_UV', 'MOTIONVECTOR', 'BLEND'):
                value(call, 'insert_multipass', value(call, 'active_render_data', doc), 'VPBUFFER_' + symbol)
            expanded = render_tree(call, doc)
            first = sum(len(row['path']) == 1 for row in expected)
            if expanded[:-4] != expected or [row['path'] for row in expanded[-4:]] != [[first+i] for i in range(4)]:
                raise AcceptanceFailure('render_persistent_hierarchy', 'flat pass insertion changed the tree')
            expected = expanded
            blend_state(call, doc, (True, False))
        receipt = call('save_copy', doc)
        if receipt['value'] is not True:
            raise AcceptanceFailure('scenario_save', 'field/render save failed')
        artifact = receipt['artifact']
        local.input = Path(artifact['path'])
    with start(local) as (worker, manifest, identity):
        if identity != expected_identity:
            raise AcceptanceFailure('scenario_reopen_identity', 'field/render reopened native build mismatch')
        call, doc = bind(worker, manifest, identity)
        if scenario == 'fields':
            owner = find_named(call, doc, name)
            observed = fields(call, owner, field_path(call, owner))
        else:
            observed = render_tree(call, doc)
        if observed != expected:
            raise AcceptanceFailure(scenario + '_reopen_state', scenario + ' fresh-process persistence differs')
        if scenario == 'render':
            # This process has no creation receipt for the saved pass.
            node = blend_state(call, doc, (True, False))
            call('set_blend_channel', node, 'MULTIPASSOBJECT_SHADOW', True, False, True)
            blend_state(call, doc, (True, True))
            call('set_blend_channel', node, 'MULTIPASSOBJECT_DIFFUSE', True, True, False)
            blend_state(call, doc, (False, True))
            if render_tree(call, doc) != expected:
                raise AcceptanceFailure('render_persistent_hierarchy', 'Blend edit changed pass hierarchy')
            receipt = call('save_copy', doc)
            if receipt['value'] is not True:
                raise AcceptanceFailure('scenario_save', 'edited Blend save failed')
            artifact = receipt['artifact']
            local.input = Path(artifact['path'])
    if scenario == 'render':
        with start(local) as (worker, manifest, identity):
            if identity != expected_identity:
                raise AcceptanceFailure('scenario_reopen_identity', 'edited Blend build mismatch')
            call, doc = bind(worker, manifest, identity)
            if render_tree(call, doc) != expected:
                raise AcceptanceFailure('render_reopen_state', 'edited pass hierarchy differs')
            blend_state(call, doc, (False, True))
    return dict(scenario=scenario, edits_verified=True, fresh_process_reopen_verified=True,
                **({'existing_blend_verified': True, 'reopen_processes': 2} if scenario == 'render' else {}),
                scene_sha256=artifact['sha256'])
