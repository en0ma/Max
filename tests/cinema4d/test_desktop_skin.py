"""Exercise the desktop Skin client over MCP stdio and synthetic native receipts."""
import asyncio
import struct
import tempfile
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from capability_registry.desktop import rows
from host.cinema4d import desktop_mcp as desktop
from host.cinema4d.native_wire import HEADER, RESULT_HEADER
from tests.cinema4d.test_desktop_mcp import Fixture


class SkinFixture(Fixture):
    def __init__(self, root, fault):
        super().__init__(root)
        self.fault = fault
        self.joints = []
        self.maps = [[0.] * 6, [0.] * 6]
        self.staged = []
        self.frame = 0
        self.identity = [0.,0.,0.,1.,0.,0.,0.,1.,0.,0.,0.,1.]

    def dispatch(self, raw):
        _, sequence, signature, receiver, _ = HEADER.unpack_from(raw)
        method = next(r['method'] for r in rows() if r['id'] == 'ob:'+signature.hex())
        values = self.arguments(raw)

        def reply(tag, data):
            self.calls.append(method)
            payload = struct.pack('<I', len(data)) if tag in (14,15) else b''
            fmt = {1:'i', 2:'d', 4:'12d', 5:'?', 6:'I', 14:str(len(data))+'d', 15:str(len(data))+'i', 8:''}[tag]
            return RESULT_HEADER.pack(b'OR03', sequence, signature, receiver, 0, tag)+payload+struct.pack('<'+fmt, *data)

        if method == 'description_at':
            assert values[0] == 'ident:ID_BASEOBJECT_REL_POSITION'
            self.calls.append(method)
            path = b'910:23:0|Position'
            return RESULT_HEADER.pack(b'OR03', sequence, signature, receiver, 0, 7)+struct.pack('<H',len(path))+path
        if method == 'set_time':
            self.frame = round(values[0]*30)
            root = self.joints[0]
            self.objects[root]['pos'][0] = next(iter(self.tracks.values()))['keys'][self.frame]
            return reply(8, [])
        if method == 'deform_cache_points':
            mesh = self.objects[receiver]['mesh']
            if values == [0, 1, 3]:
                matrix = self.identity[:]
                if self.fault == 'placement':matrix[0] = 5.
                return reply(14, [self.frame,30,1,0,-1,0,5100,6,2,*matrix])
            if len(values) == 3:
                faces = mesh['faces'][:]
                if self.fault == 'topology':faces[0] = 2
                return reply(15, [self.frame,30,2,0,6,*faces])
            points = mesh['points'][:]
            for i in range(6):
                influence = sum(row[i] for row in self.maps)
                points[3*i] += influence*self.objects[self.joints[0]]['pos'][0]
            if self.fault == 'control':points[0] += 1.
            return reply(14, [0 if self.fault == 'stale' else self.frame,30,6,0,0,*points])
        if method == 'first_object':return reply(6, [0])
        if method == 'up':return reply(6, [self.objects[receiver]['parent']])
        if method == 'get_type':return reply(1, [1019365])
        if method == 'add_joint':
            self.joints.append(values[0])
            self.leases.clear()
            return reply(1, [len(self.joints)-1])
        if method == 'joint_count':return reply(1, [len(self.joints)])
        if method == 'weight_joint':return reply(6, [self.joints[values[0]]])
        if method == 'weight_geometry_matrix':return reply(4, self.identity)
        if method == 'set_bind_pose':
            assert values == [False]
            self.leases.clear()
            return reply(5, [True])
        if method == 'joint_rest_state':
            state = self.identity*4+[100.]
            state[25] = 100.*values[0]
            state[37] = -state[25]
            if self.fault == 'rest' and len(self.staged) == 2:state[48] += 1.
            return reply(14, state)
        if method in ('joint_weight_count', 'joint_index_weight'):
            pairs = [(i,w) for i,w in enumerate(self.maps[values[0]]) if w]
            if method == 'joint_weight_count':return reply(1, [len(pairs)])
            if self.fault == 'indexed':pairs.pop()
            return reply(14, [len(pairs), 0, 6, *(v for pair in reversed(pairs) for v in pair)])
        if method == 'joint_weight_map':return reply(14, [6., 0., *self.maps[values[0]]])
        if method == 'joint_weight':return reply(2, [self.maps[values[0]][values[1]]])
        if method == 'set_joint_weight_maps':
            assert receiver in self.leases and values[0] == self.joints+[6, len(self.staged), 0]
            assert values[1][:6] == [0.]*6
            self.staged.append(values[1][6:])
            if len(self.staged) == 2:
                assert values[2] is True
                totals = [sum(column) for column in zip(*self.staged)]
                assert totals == [0.] + [.5]*5
                self.maps = [[w / (t or 1.) for w, t in zip(row, totals)] for row in self.staged]
                self.leases.clear()
                if self.fault == 'weight':self.maps[0][2] = .5
            return reply(5, [len(self.staged) == 2 or self.fault == 'early'])
        return super().dispatch(raw)


class DesktopSkinTests(unittest.TestCase):
    def test_authoring_and_failed_readback(self):
        self.run_cases('skin-smoke', (None, 'early', 'weight', 'rest', 'indexed'))

    def test_preview_and_corrupt_cache(self):
        self.run_cases('skin-preview', (None, 'control', 'topology', 'stale', 'placement'))

    def run_cases(self, command, faults):
        import mcp
        actual = mcp.StdioServerParameters
        def parameters(**kwargs):
            kwargs['args'] = ['-c','from host.cinema4d import desktop_mcp as d; d.checkout_revision=lambda:"'+('1'*40)+'"; d.main()',*kwargs['args'][2:]]
            return actual(**kwargs)
        for fault in faults:
            with self.subTest(fault=fault), tempfile.TemporaryDirectory() as tmp, patch.object(mcp,'StdioServerParameters',parameters):
                fixture = SkinFixture(tmp, fault)
                thread = threading.Thread(target=fixture.run)
                thread.start()
                args = SimpleNamespace(session=fixture.directory, bundle=fixture.bundle, archive=fixture.archive,
                                       startup_timeout=5, command=command)
                try:
                    if fault:
                        with self.assertRaises(ExceptionGroup):asyncio.run(desktop.smoke(args))
                        self.assertNotIn('save_copy', fixture.calls)
                    else:
                        result = asyncio.run(desktop.smoke(args))
                        if command == 'skin-smoke':
                            self.assertTrue(result['native_save_reload_verified'])
                            self.assertEqual(result['weights_checked'], 12)
                            self.assertFalse(result['deformation_verified'])
                        else:
                            self.assertTrue(result['deformation_verified'])
                            self.assertEqual(result['frames'], [0,12,24])
                            self.assertNotIn('save_copy', fixture.calls)
                    thread.join(5)
                    self.assertIsNone(fixture.error)
                finally:
                    fixture.stop.set()
                    thread.join(5)
