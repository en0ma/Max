"""Skin authoring/orchestration doubles; these do not execute licensed C4D."""
from contextlib import contextmanager
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from host.cinema4d import native_skin_acceptance as skin
from host.cinema4d.external_session import ExternalSession
from host.cinema4d.native_wire import encode_request


class SkinFixture:
    namespace = 'c'*32
    def __init__(self, state=None, fault=None):
        self.worker = SimpleNamespace(namespace=self.namespace, sequence=0)
        self.binding = ExternalSession(self.worker)
        self.ids = {row['method']: key for key,row in self.binding.rows.items()}
        self.doc = self.namespace+':document'
        self.state = deepcopy(state) if state else dict(nodes={}, tags={}, tracks={}, owned={}, time=0., frame=-1)
        self.calls = [];self.fault = fault;self.saved = None

    def call(self, method, receiver, *args):
        self.binding.prepare(self.ids[method], dict(receiver_id=receiver, arguments=list(args)))
        self.worker.sequence += 1;self.calls.append((method, receiver, args))
        nodes, tags, tracks, owned = (self.state[k] for k in ('nodes','tags','tracks','owned'))
        result = None
        if method in ('alloc_object','alloc_polygon','alloc_tag','alloc_track'):
            base = 0x50000000 if method == 'alloc_tag' else 0x70000000 if method == 'alloc_track' else 0x40000000
            ident = self.namespace+':d'+str(base+len(self.calls))
            owned[ident] = (method, deepcopy(args));result = ident
        elif method == 'insert_object':
            factory, values = owned.pop(args[0]);ident = self.namespace+':e'+str(len(nodes)+1)
            nodes[ident] = dict(type=values[0] if factory == 'alloc_object' else 'mesh', parent=args[1], pos=[0.,0.,0.], name='Node')
            if factory == 'alloc_polygon':nodes[ident].update(points=values[2], faces=values[3])
            result = ident
        elif method == 'set_name':nodes[receiver]['name'] = args[0]
        elif method == 'set_pos':nodes[receiver]['pos'] = args[0]
        elif method in ('first_object','down','next_object','up'):
            if method == 'up':result = nodes[receiver]['parent']
            else:
                parent = None if method == 'first_object' else receiver if method == 'down' else nodes[receiver]['parent']
                siblings = [i for i,node in nodes.items() if node['parent'] == parent]
                index = siblings.index(receiver)+1 if method == 'next_object' else 0
                result = siblings[index] if index < len(siblings) else None
        elif method == 'get_name':result = nodes[receiver]['name']
        elif method == 'insert_tag':
            owned.pop(args[0]);ident = self.namespace+':t536870913'
            tags[ident] = dict(owner=receiver, joints=[], maps=[], geometry=skin.IDENTITY[:], rest=[])
            result = ident
        elif method == 'first_tag':result = next((i for i,t in tags.items() if t['owner'] == receiver), None)
        elif method == 'next_tag':result = None
        elif method == 'get_type':result = 1019365
        elif method == 'add_joint':
            tag = tags[receiver];tag['joints'].append(args[0]);tag['maps'].append([0.]*6)
            result = len(tag['joints'])-1
        elif method == 'set_bind_pose':
            tag = tags[receiver]
            for index, joint in enumerate(tag['joints']):
                matrix = skin.IDENTITY[:];inverse = skin.IDENTITY[:]
                matrix[1] = 100. if index else 0.;inverse[1] = -matrix[1]
                tag['rest'].append(skin.IDENTITY*2+matrix+inverse+[100.])
            result = True
        elif method == 'joint_count':result = len(tags[receiver]['joints'])
        elif method == 'weight_joint':result = tags[receiver]['joints'][args[0]]
        elif method == 'joint_rest_state':result = tags[receiver]['rest'][args[0]]
        elif method == 'weight_geometry_matrix':result = tags[receiver]['geometry']
        elif method == 'joint_weight_map':result = dict(count=6, offset=0, weights=tags[receiver]['maps'][args[0]])
        elif method == 'set_joint_weight_maps':
            item = args[0];tag = tags[receiver]
            assert item['before'] == tag['maps'][item['joint_index']]
            tag.setdefault('staged', {})[item['joint_index']] = item['after']
            result = len(tag['staged']) == 2
            if result:tag['maps'] = [tag['staged'][i] for i in range(2)];del tag['staged']
        elif method == 'description_at':result = dict(path='1000:23:0')
        elif method == 'insert_track':
            owned.pop(args[0]);ident = self.namespace+':a872415233'
            tracks[ident] = dict(owner=receiver, keys=[]);result = ident
        elif method == 'first_track':result = next(i for i,t in tracks.items() if t['owner'] == receiver)
        elif method == 'track_add_key':
            value = args[1]['value'];tracks[receiver]['keys'].append(dict(time=dict(numerator=args[0], denominator=30),
                value=value, interpolation='LINEAR'));result = value
        elif method == 'track_curve':result = dict(count=3, keys=tracks[receiver]['keys'])
        elif method == 'mesh_point_slice':result = nodes[receiver]['points']
        elif method == 'mesh_face_slice':result = nodes[receiver]['faces']
        elif method == 'get_pos':result = [skin.MOTION[self.state['frame']],0.,0.] if self.fault == 'transform_only' else nodes[receiver]['pos']
        elif method == 'get_fps':result = 30
        elif method == 'get_time':result = self.state['time']
        elif method == 'set_time':self.state['time'] = args[0]
        elif method == 'evaluate':
            self.state['frame'] += 1
            assert abs(self.state['time']-self.state['frame']/30) < 1e-10
            self.binding.evaluated = True
            result = True
        elif method == 'deform_cache_points':
            frame = self.state['frame']
            if self.fault == 'missing_cache':return dict(value=None)
            if type(args[1]) is dict:
                result = dict(frame=frame, fps=30, count=2, offset=0, point_count=6, faces=skin.FACES[:])
                if self.fault == 'topology':result['faces'][0] = 1
            else:
                points = skin.POINTS[:]
                for point in range(0 if self.fault == 'control' else 1,6):
                    points[3*point] += 0. if self.fault == 'undeformed' else skin.MOTION[frame]
                result = dict(frame=frame, fps=30, count=6, offset=0, points=points)
                if self.fault == 'stale_frame':result['frame'] += 1
        elif method == 'save_copy':
            self.saved = deepcopy(self.state)
            return dict(value=True, artifact=dict(path='authored.c4d', sha256='a'*64))
        else:raise AssertionError(method)
        return dict(value=deepcopy(result))


class SkinTests(unittest.TestCase):
    identity = ('sdk','host','binary')

    def run_scenario(self, fault=None):
        sessions = [];saved = None
        @contextmanager
        def start(_):
            nonlocal saved
            fixture = SkinFixture(saved, fault=fault if sessions else None);sessions.append(fixture)
            if fault == 'rest_reopen' and len(sessions) == 2:
                next(iter(fixture.state['tags'].values()))['rest'][0][-1] += 1.
            identity = ('sdk','host','other binary') if fault == 'binary_reopen' and len(sessions) == 2 else self.identity
            yield fixture, None, identity
            if fixture.saved is not None:saved = fixture.saved
        with patch.object(skin, 'bind', lambda worker,*_: (worker.call,worker.doc)):
            report = skin.run_translation(SimpleNamespace(), Path('source.c4d'), self.identity, start=start)
        return report, sessions

    def test_author_save_and_two_fresh_evaluation_processes(self):
        report, sessions = self.run_scenario()
        self.assertTrue(report['deformation_verified']);self.assertTrue(report['fresh_process_reopen_verified'])
        self.assertEqual(len(sessions),3);self.assertEqual(report['animated_joints'],1)
        self.assertEqual(sum(m=='evaluate' for s in sessions for m,_,_ in s.calls),6)
        self.assertEqual(sum(m=='set_bind_pose' for s in sessions for m,_,_ in s.calls),1)
        self.assertEqual(report['frames'],[0,1,2])
        self.assertFalse(any(m=='set_pos' for s in sessions[1:] for m,_,_ in s.calls))

    def test_native_cache_and_control_failures_cannot_pass_as_deformation(self):
        for fault in ('missing_cache','undeformed','control','topology','stale_frame','transform_only'):
            with self.subTest(fault=fault), self.assertRaises(skin.AcceptanceFailure):self.run_scenario(fault)

    def test_reopened_rest_or_binary_drift_fails_before_evaluation(self):
        for fault, label in (('rest_reopen','skin_reopen_state'), ('binary_reopen','scenario_reopen_identity')):
            with self.subTest(fault=fault), self.assertRaises(skin.AcceptanceFailure) as stopped:
                self.run_scenario(fault)
            self.assertEqual(stopped.exception.acceptance_check, label)

    def test_bind_wire_requires_false_and_the_scoped_tag_receiver(self):
        fixture = SkinFixture();calls=[]
        def exchange(ident,receiver,args):
            encode_request(1,ident,receiver,args);calls.append((receiver,args));return 'verified',[True]
        fixture.worker.exchange_contextual = exchange
        ident = fixture.ids['set_bind_pose'];tag = fixture.namespace+':t536870913'
        result = fixture.binding.invoke(ident,dict(receiver_id=tag,arguments=[False]))
        self.assertTrue(result['result']['value']);self.assertEqual(calls,[(536870913,[False])])
        for receiver,args in ((tag,[True]),(fixture.doc,[False]),(tag,[])):
            with self.assertRaises(ValueError):fixture.binding.prepare(ident,dict(receiver_id=receiver,arguments=args))
        self.assertEqual(len(calls),1)
