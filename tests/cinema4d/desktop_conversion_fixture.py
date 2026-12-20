"""Synthetic conversion owner for protocol/recipe tests, not SDK evidence."""
from copy import deepcopy
import struct
from capability_registry.desktop import rows
from host.cinema4d.native_wire import HEADER, RESULT_HEADER
from tests.cinema4d.test_desktop_mcp import Fixture


class ConversionFixture(Fixture):
    def __init__(self, *args):
        super().__init__(*args)
        # The full preservation pass makes hundreds of real stdio calls.
        self.owner_timeout = 120
        self.mutate_source = False
        self.corrupt_hierarchy = False
        self.corrupt_split = False

    def dispatch(self, raw):
        _, sequence, signature, receiver, _ = HEADER.unpack_from(raw)
        method = next(r['method'] for r in rows() if r['id'] == 'ob:'+signature.hex())
        values = self.arguments(raw)
        conversion = method == 'modeling_command' and values[0] in (
            'MCOMMAND_MAKEEDITABLE', 'MCOMMAND_CURRENTSTATETOOBJECT', 'MCOMMAND_JOIN', 'MCOMMAND_SPLIT')
        tree_insert = method == 'insert_object' and '_tree' in self.detached.get(values[0], {})
        handled = conversion or tree_insert or method in (
            'first_object', 'down', 'up', 'next_object', 'get_rot', 'get_scale', 'get_type', 'free_object')
        if not handled:
            return super().dispatch(raw)
        self.calls.append(method)
        tag, payload = 8, b''

        def resource(value):
            return 6, struct.pack('<I', value or 0)

        def box(source):
            x, y, z = [v/2 for v in source['parameter']]
            return dict(points=[v for p in ((-x,-y,-z),(x,-y,-z),(x,y,-z),(-x,y,-z),
                                           (-x,-y,z),(x,-y,z),(x,y,z),(-x,y,z)) for v in p],
                        faces=[0,3,2,1,4,5,6,7,0,1,5,4,3,7,6,2,0,4,7,3,1,2,6,5])

        if method == 'get_type':
            kind = self.objects[receiver]['type']
            number = 5100 if isinstance(kind, dict) else {'Onull':5140, 'Ocube':5159, 'Osds':1007455}[kind]
            tag, payload = 1, struct.pack('<i', number)
        elif method in ('get_rot', 'get_scale'):
            value = self.objects[receiver].get('rot', [0.,0.,0.]) if method == 'get_rot' else [1.,1.,1.]
            tag, payload = 3, struct.pack('<3d', *value)
        elif method in ('first_object', 'down', 'next_object', 'up'):
            if method == 'up':
                ident = self.objects[receiver]['parent']
            else:
                parent = None if method == 'first_object' else receiver if method == 'down' else self.objects[receiver]['parent']
                siblings = [i for i, row in self.objects.items() if row['parent'] == parent]
                index = siblings.index(receiver)+1 if method == 'next_object' else 0
                ident = siblings[index] if index < len(siblings) else None
            tag, payload = resource(ident)
        elif tree_insert:
            if values[0] not in self.detached:
                return RESULT_HEADER.pack(b'OR03', sequence, signature, receiver, 3, 0)
            tree = self.detached.pop(values[0])['_tree']
            def insert(node, parent):
                ident = len(self.objects)+1
                kind = deepcopy(node.get('mesh', node.get('type', 'Onull')))
                self.objects[ident] = dict(type=kind, parent=parent, name='Native Result', pos=node.get('pos', [0.,0.,0.]))
                if isinstance(kind, dict):
                    self.objects[ident]['mesh'] = kind
                for child in node.get('children', []):
                    insert(child, ident)
                return ident
            tag, payload = resource(insert(tree, None if self.corrupt_hierarchy else values[1]))
        elif method == 'free_object':
            if values[0] not in self.detached:
                return RESULT_HEADER.pack(b'OR03', sequence, signature, receiver, 3, 0)
            self.detached.pop(values[0])
        elif conversion:
            source = self.objects[receiver]
            command = values[0]
            if command == 'MCOMMAND_MAKEEDITABLE':
                tree = dict(mesh=box(source), pos=source['pos'][:])
            elif command == 'MCOMMAND_CURRENTSTATETOOBJECT':
                child = next(row for row in self.objects.values() if row['parent'] == receiver)
                # Deliberately return a hierarchy so root/child transfer is tested.
                tree = dict(type='Onull', children=[dict(mesh=box(child)), dict(mesh=box(child), pos=[120.,0.,0.])])
            elif command == 'MCOMMAND_JOIN':
                points, faces = [], []
                for child in self.objects.values():
                    if child['parent'] != receiver:
                        continue
                    mesh = child['mesh'];offset = len(points)//3
                    for i in range(0, len(mesh['points']), 3):
                        points.extend(a+b for a,b in zip(mesh['points'][i:i+3], child['pos']))
                    faces.extend(i+offset for i in mesh['faces'])
                tree = dict(mesh=dict(points=points, faces=faces), pos=source['pos'][:])
            else:
                assert values[1:3] == [1, [1]]
                mesh = source['mesh'];face = mesh['faces'][4:8]
                points = [v for i in face for v in mesh['points'][3*i:3*i+3]]
                if self.corrupt_split:
                    points[0] += 1.
                tree = dict(mesh=dict(points=points, faces=[0,1,2,3]))
            if self.mutate_source:
                source['pos'][0] += 1.
            ident = 0x40001000+len(self.calls)
            self.detached[ident] = dict(_tree=tree)
            tag, payload = resource(ident)
        return RESULT_HEADER.pack(b'OR03', sequence, signature, receiver, 0, tag)+payload
