from contextlib import contextmanager
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from host.cinema4d import native_field_render_acceptance as scenario


class FieldFixture:
    def __init__(self):
        self.layers = []
        self.stale = False

    def page(self):
        return dict(count=len(self.layers), offset=0, flags=1, layers=[
            dict(index=i, parent=p, branch='root' if p is None else 'child',
                 sibling=sum(x[0] == p for x in self.layers[:i]), type=t,
                 has_mask=False, flags=0, channels=3, strength=s,
                 blending_mode=b, linked=None, secondary_type=0)
            for i, (p, t, s, b) in enumerate(self.layers)])

    def __call__(self, method, receiver, *args):
        result = None
        if method in ('alloc_object', 'insert_object'):
            result = 'owner'
        elif method == 'description_at':
            result = dict(path='1000:1:0')
        elif method == 'field_layers':
            result = self.page()
        elif method == 'append_field_folder':
            self.layers.append([None, 1, 1., 0])
        elif method == 'append_field_solid_layer':
            prior = args[1]
            if 'parent' in prior:
                self.layers.insert(prior['parent'] + 1, [prior['parent'], 2, 1., 0])
            else:
                self.layers.append([None, 2, 1., 0])
        elif method == 'set_field_strength':
            self.layers[args[1]][2] = args[3]
        elif method == 'set_field_blend':
            self.layers[args[1]][3] = 1
        elif method == 'field_move_before':
            source, destination = args[1], args[3]
            layer = self.layers.pop(source)
            layer[0] = self.layers[destination][0]
            self.layers.insert(destination, layer)
        elif method == 'free_field_subtree':
            index = args[1]
            end = index + 1
            while end < len(self.layers) and self.layers[end][0] is not None and self.layers[end][0] >= index:
                end += 1
            del self.layers[index:end]
            if self.stale:
                self.layers[1][2] = .9
        elif method != 'set_name':
            raise AssertionError(method)
        return {'value': deepcopy(result)}


class RenderFixture:
    def __init__(self):
        self.nodes = {'existing': dict(kind=9, children=[])}
        self.roots = ['existing']
        self.counter = 0
        self.corrupt = False

    def __call__(self, method, receiver, *args):
        result = None
        if method == 'active_render_data':
            result = 'root'
        elif method == 'first_multipass':
            result = self.roots[0] if self.roots else None
        elif method == 'multipass_child':
            children = self.nodes[receiver]['children']
            result = children[0] if children else None
        elif method == 'next_multipass':
            peers = self.roots
            for node in self.nodes.values():
                if receiver in node['children']:
                    peers = node['children']
                    break
            index = peers.index(receiver) + 1
            result = peers[index] if index < len(peers) else None
        elif method == 'parameter_get':
            assert args == ('MULTIPASSOBJECT_TYPE', 0)
            result = dict(kind='int32', value=self.nodes[receiver]['kind'])
        elif method in ('insert_multipass', 'insert_multipass_child'):
            self.counter += 1
            result = 'pass' + str(self.counter)
            kinds = dict(VPBUFFER_REFLECTION_FOLDER=10, VPBUFFER_REFLECTION_LAYER=11,
                         VPBUFFER_SPECULAR_FOLDER=12, VPBUFFER_SPECULAR_LAYER=13,
                         VPBUFFER_BLEND=14, VPBUFFER_MAT_UV=15, VPBUFFER_MAT_NORMAL=16,
                         VPBUFFER_MOTIONVECTOR=17)
            self.nodes[result] = dict(kind=kinds[args[0]], children=[])
            if args[0] == 'VPBUFFER_BLEND':
                self.nodes[result]['channels'] = [True, False]
            (self.roots if receiver == 'root' else self.nodes[receiver]['children']).append(result)
            if self.corrupt:
                self.nodes['existing']['kind'] = 99
        elif method in ('blend_channel', 'set_blend_channel'):
            index = ('MULTIPASSOBJECT_DIFFUSE', 'MULTIPASSOBJECT_SHADOW').index(args[0])
            channels = self.nodes[receiver]['channels']
            if method == 'blend_channel':
                result = channels[index]
            else:
                assert list(args[1:3]) == channels
                channels[index] = args[3]
        elif method == 'free_multipass':
            for peers in [self.roots, *(n['children'] for n in self.nodes.values())]:
                if receiver in peers:
                    peers.remove(receiver)
                    break
            del self.nodes[receiver]
        else:
            raise AssertionError(method)
        return {'value': result}


class FieldRenderAcceptanceTests(unittest.TestCase):
    def test_field_edits_preserve_retained_subtree(self):
        fixture = FieldFixture()
        result = scenario.exercise_fields(fixture, 'doc', 'fixture')
        self.assertEqual(result['count'], 2)
        self.assertEqual(result['layers'][1]['parent'], 0)
        self.assertEqual(result['layers'][1]['strength'], .25)

    def test_field_preservation_failure(self):
        fixture = FieldFixture()
        fixture.stale = True
        with self.assertRaisesRegex(RuntimeError, 'retained layers'):
            scenario.exercise_fields(fixture, 'doc', 'fixture')

    def test_render_creation_removal_and_preservation(self):
        fixture = RenderFixture()
        result = scenario.exercise_render(fixture, 'doc')
        self.assertEqual([r['kind'] for r in result], [9, 10, 11, 12, 13])
        self.assertEqual([r['path'] for r in result], [[0], [1], [1, 0], [2], [2, 0]])

    def test_render_pass_types_do_not_require_visible_descriptions(self):
        fixture = RenderFixture()
        # RenderFixture deliberately has no description_at route.
        result = scenario.exercise_render(fixture, 'doc')
        self.assertEqual([row['kind'] for row in result], [9, 10, 11, 12, 13])
        def wrong_type(method, receiver, *args):
            if method == 'parameter_get':
                return {'value': {'kind': 'real', 'value': 10.}}
            return fixture(method, receiver, *args)
        with self.assertRaises(scenario.AcceptanceFailure) as caught:
            scenario.render_tree(wrong_type, 'doc')
        self.assertEqual(caught.exception.acceptance_check, 'render_pass_kind')

    def test_render_unrelated_pass_change_and_cycle(self):
        fixture = RenderFixture()
        fixture.corrupt = True
        with self.assertRaisesRegex(RuntimeError, 'unrelated outputs'):
            scenario.exercise_render(fixture, 'doc')
        fixture = RenderFixture()
        fixture.nodes['existing']['children'].append('existing')
        with self.assertRaisesRegex(RuntimeError, 'cycle'):
            scenario.render_tree(fixture, 'doc')

    def test_field_reopen_uses_saved_source(self):
        identity = ('sdk', 'host', 'binary')
        expected = {'count': 0, 'offset': 0, 'flags': 1, 'layers': []}
        sources = []
        @contextmanager
        def start(args):
            sources.append(args.input)
            yield object(), {}, identity
        def call(*args):
            return dict(value=True, artifact=dict(path='saved.c4d', sha256='digest'))
        with patch.object(scenario, 'bind', return_value=(call, 'doc')), patch.object(
                scenario, 'exercise_fields', return_value=expected), patch.object(
                scenario, 'find_named', return_value='owner'), patch.object(
                scenario, 'field_path', return_value='path'), patch.object(
                scenario, 'fields', side_effect=[expected, {'changed': True}]):
            result = scenario.run_scenario(SimpleNamespace(), 'source.c4d', identity, 'fields', start=start)
            self.assertEqual(sources, [Path('source.c4d'), Path('saved.c4d')])
            self.assertTrue(result['fresh_process_reopen_verified'])
            with self.assertRaisesRegex(RuntimeError, 'persistence differs'):
                scenario.run_scenario(SimpleNamespace(), 'source.c4d', identity, 'fields', start=start)

    def test_blend_edit_after_reopen_and_final_persistence(self):
        identity = ('sdk', 'host', 'binary')
        for fault in (None, 'tree', 'channel', 'ignored', 'final_tree', 'final_channel'):
            saved = {Path('source.c4d'): RenderFixture()}
            sources = []
            @contextmanager
            def start(args):
                sources.append(args.input)
                fixture = deepcopy(saved[args.input])
                step = len(sources)
                if (step == 2 and fault == 'tree') or (step == 3 and fault == 'final_tree'):
                    fixture.nodes['existing']['kind'] += 1
                if (step == 2 and fault == 'channel') or (step == 3 and fault == 'final_channel'):
                    fixture.nodes[fixture.roots[-1]]['channels'] = [True, True]
                def call(method, receiver, *values):
                    if method == 'save_copy':
                        path = str(step) + '.c4d'
                        saved[Path(path)] = deepcopy(fixture)
                        return dict(value=True, artifact=dict(path=path, sha256=str(step)))
                    if method == 'set_blend_channel':
                        self.assertEqual(step, 2)
                        if fault == 'ignored':
                            return dict(value=None)
                    return fixture(method, receiver, *values)
                yield call, {}, identity
            with self.subTest(fault=fault), patch.object(scenario, 'bind', lambda worker,*_: (worker,'doc')):
                if fault:
                    with self.assertRaises(scenario.AcceptanceFailure):
                        scenario.run_scenario(SimpleNamespace(), 'source.c4d', identity, 'render', start=start)
                else:
                    result = scenario.run_scenario(SimpleNamespace(), 'source.c4d', identity, 'render', start=start)
                    self.assertTrue(result['existing_blend_verified'])
                    self.assertEqual(result['scene_sha256'], '2')
                    self.assertEqual(sources, list(map(Path, ('source.c4d', '1.c4d', '2.c4d'))))
