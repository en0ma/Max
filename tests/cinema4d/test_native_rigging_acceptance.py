from contextlib import contextmanager
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from host.cinema4d import native_rigging_acceptance as rig


class RiggingAcceptanceTests(unittest.TestCase):
    def test_native_call_failure_preserves_only_its_reviewed_method_label(self):
        from threading import RLock
        from host.cinema4d.native_external_acceptance import bind
        worker=SimpleNamespace(namespace='a'*32,nonce='a'*32,sequence=0,lock=RLock(),
            execute=lambda *_:None,close=lambda:None)
        def fail(*_):raise RuntimeError('native typed call rejected: 4')
        worker.exchange_contextual=fail
        call,doc=bind(worker,None,('a'*64,'fixture','b'*64))
        with self.assertRaises(RuntimeError) as stopped:call('first_object',doc)
        self.assertEqual(stopped.exception.native_method,'first_object')

    def test_weight_tag_search_handles_storage_tags_and_rejects_ambiguous_or_cyclic_chains(self):
        for chain, expected in (([5600, 5604, rig.TWEIGHTS], 2),
                                ([rig.TWEIGHTS, 5600, 5604], 0),
                                ([rig.TWEIGHTS], 0),
                                ([5600, 5604], None),
                                ([rig.TWEIGHTS, rig.TWEIGHTS], None)):
            def call(method, receiver, *args):
                if method == 'first_tag':
                    value = 'tag0'
                elif method == 'get_type':
                    value = chain[int(receiver[3:])]
                elif method == 'next_tag':
                    i = int(receiver[3:]) + 1
                    value = 'tag' + str(i) if i < len(chain) else None
                else:
                    self.fail(method)
                return {'value': value}
            if expected is None:
                with self.assertRaises(rig.AcceptanceFailure) as caught:
                    rig.weight_tag(call, 'mesh')
                self.assertEqual(caught.exception.acceptance_check, 'rig_tag_search')
            else:
                self.assertEqual(rig.weight_tag(call, 'mesh'), 'tag' + str(expected))
        def cycle(method, receiver, *args):
            return {'value': rig.TWEIGHTS if method == 'get_type' else 'cycle'}
        with self.assertRaisesRegex(rig.AcceptanceFailure, 'cycle'):
            rig.weight_tag(cycle, 'mesh')

    def states(self):
        before = dict(geometry=list(range(12)), rest=[list(range(49))] * 2,
                      joints=['joint 0', 'joint 1'], maps=[[0.] * rig.POINTS for _ in range(2)])
        after = deepcopy(before)
        after['maps'] = [[w] * rig.POINTS for w in (.25, .75)]
        return before, after

    def exercise(self, *, premature=False, changed_rest=False, quantized=False, wrong_weights=False):
        before, after = self.states()
        if changed_rest:
            after['rest'][0][0] = 9
        if quantized:
            after['maps'] = [[rig.float32(int(weight * 65535) / 65535) for weight in row]
                             for row in after['maps']]
        if wrong_weights:
            after['maps'][0][-1] = .25 - 2. / 65535.
        pages = []
        allocated = []
        attached = []
        def call(method, receiver, *args):
            if method == 'set_joint_weight_maps':
                pages.append(args[0])
                return {'value': True if premature else len(pages) == 4}
            if method == 'add_joint':
                attached.append(args[0])
                return {'value': len(attached) - 1}
            if method == 'alloc_object':
                allocated.append('joint' + str(len(allocated)))
                return {'value': allocated[-1]}
            if method == 'insert_object':
                return {'value': args[0]}
            return {'value': 'fixture'}
        with patch.object(rig, 'weight_tag', return_value='tag'), patch.object(rig, 'observe', side_effect=[before, after]):
            result = rig.exercise(call, 'document', 'mesh')
        return pages, result

    def test_complete_upload_pages_and_prior_slices(self):
        pages, result = self.exercise()
        self.assertEqual([(p['joint_index'], p['offset'], len(p['before'])) for p in pages],
                         [(0, 0, 2048), (0, 2048, 4), (1, 0, 2048), (1, 2048, 4)])
        self.assertTrue(all(p['before'] == [0.] * len(p['after']) for p in pages))
        self.assertEqual(result['maps'], self.states()[1]['maps'])

    def test_native_quantized_readback_and_error_bound(self):
        _, observed = self.exercise(quantized=True)
        self.assertNotEqual(observed['maps'], self.states()[1]['maps'])
        self.assertTrue(rig.weight_matches(.25, observed['maps'][0][0]))
        with self.assertRaisesRegex(RuntimeError, 'preserved state'):
            self.exercise(quantized=True, changed_rest=True)
        with self.assertRaisesRegex(RuntimeError, 'wrong weights'):
            self.exercise(wrong_weights=True)
        for bad in (-1e-8, 1. + 1e-8, float('nan'), float('inf')):
            self.assertFalse(rig.weight_matches(.25, bad))

    def test_premature_publication_and_rest_changes_fail(self):
        with self.assertRaisesRegex(RuntimeError, 'publication boundary'):
            self.exercise(premature=True)
        with self.assertRaisesRegex(RuntimeError, 'preserved state'):
            self.exercise(changed_rest=True)

    def test_map_observer_crosschecks_individual_native_reads(self):
        mismatch = False
        def call(method, receiver, *args):
            if method == 'first_tag':
                result = 'points'
            elif method == 'next_tag':
                result = {'points': 'polygons', 'polygons': 'tag', 'tag': None}[receiver]
            elif method == 'get_type':
                result = {'points': 5600, 'polygons': 5604, 'tag': rig.TWEIGHTS}[receiver]
            elif method == 'joint_count':
                result = 2
            elif method == 'weight_geometry_matrix':
                result = list(range(12))
            elif method == 'joint_rest_state':
                result = [args[0]] * 49
            elif method == 'weight_joint':
                result = 'joint' + str(args[0])
            elif method == 'get_name':
                result = receiver
            elif method == 'joint_weight_map':
                result = dict(count=rig.POINTS, offset=0, weights=[rig.float32((16383, 49151)[args[0]] / 65535)] * rig.POINTS)
            elif method == 'joint_weight':
                result = 0. if mismatch else (16383, 49151)[args[0]] / 65535
            else:
                self.fail('Unexpected native read: ' + method)
            return {'value': result}
        observed = rig.observe(call, 'mesh')
        self.assertEqual(observed['maps'], [[rig.float32(16383 / 65535)] * rig.POINTS,
                                            [rig.float32(49151 / 65535)] * rig.POINTS])
        mismatch = True
        with self.assertRaisesRegex(RuntimeError, 'independent weight differs'):
            rig.observe(call, 'mesh')

    def test_fresh_process_receipt_and_mismatch(self):
        expected = self.states()[1]
        sources = []
        identity = ('sdk', 'host', 'binary')
        @contextmanager
        def start(args):
            sources.append(args.input)
            yield object(), {}, identity
        call = lambda *args: {'value': True, 'artifact': {'path': 'saved.c4d', 'sha256': 'digest'}}
        with patch.object(rig, 'bind', return_value=(call, 'doc')), patch.object(rig, 'exercise', return_value=expected), patch.object(rig, 'find_named', return_value='mesh'), patch.object(rig, 'observe', return_value=expected):
            result = rig.run_rigging(SimpleNamespace(), 'source.c4d', identity, start=start)
        self.assertEqual(sources, [Path('source.c4d'), Path('saved.c4d')])
        self.assertTrue(result['fresh_process_reopen_verified'])
        self.assertEqual(result['weight_precision'], 'uint16_bins_float32_projection')
        self.assertEqual(result['weight_quantum'], 1. / 65535.)
        self.assertEqual(result['max_weight_error'], 0.)
        with patch.object(rig, 'bind', return_value=(call, 'doc')), patch.object(rig, 'exercise', return_value=expected), patch.object(rig, 'find_named', return_value='mesh'), patch.object(rig, 'observe', return_value={}):
            with self.assertRaisesRegex(RuntimeError, 'persistence differs'):
                rig.run_rigging(SimpleNamespace(), 'source.c4d', identity, start=start)
