import asyncio
from collections import Counter
from copy import deepcopy
from fractions import Fraction
import math
import unittest
from host.cinema4d import desktop_bell as bell

class BellFixture:
    """Semantic recipe double; no Cinema SDK execution or save proof."""
    def __init__(self):
        self.nodes={};self.pending={};self.tags={};self.tracks={};self.lease={};self.next=0
        self.bad_mesh=False;self.bad_curve=False;self.bad_keys=False;self.time=0.
    def new(self,prefix):
        self.next+=1;return prefix+str(self.next)
    async def __call__(self,method,receiver,*args):
        if method=='get_fps':return 30
        if method=='get_min_time':return 0.
        if method=='get_time':return self.time
        if method=='get_max_time':return 3.
        if method=='alloc_object':
            key=self.new('d');self.pending[key]=dict(kind=args[0]);return key
        if method=='alloc_polygon':
            key=self.new('d');self.pending[key]=dict(kind='mesh',points=args[2],faces=args[3]);return key
        if method=='insert_object':
            key=self.new('e');self.nodes[key]=self.pending.pop(args[0]);self.nodes[key]['parent']=args[1];return key
        if method=='alloc_material':
            key=self.new('d');self.pending[key]=dict(kind='material');return key
        if method=='insert_material':
            key=self.new('e');self.nodes[key]=self.pending.pop(args[0]);return key
        if method in ('set_name','set_pos','set_rot'):
            self.nodes[receiver][method]=args[0];return None
        if method=='mesh_point_count':return len(self.nodes[receiver]['points'])//3
        if method=='mesh_face_count':return len(self.nodes[receiver]['faces'])//4
        if method=='mesh_point_slice':
            values=list(self.nodes[receiver]['points'])
            if self.bad_mesh:values[0]+=1
            return values
        if method=='mesh_face_slice':return list(self.nodes[receiver]['faces'])
        if method=='description_at':return dict(path=args[0])
        if method=='parameter_set':self.nodes[receiver][args[0]]=deepcopy(args[1]);return True
        if method=='parameter_get':return self.nodes[receiver][args[0]]
        if method=='material_channel':return True
        if method=='alloc_tag':
            key=self.new('d');self.pending[key]=dict(kind=args[0]);return key
        if method=='insert_tag':
            key=self.new('t');self.tags[key]=dict(self.pending.pop(args[0]),owner=receiver,material=None);self.lease[key]=key;return key
        if method=='get_type':return 5616 if self.tags[self.lease[receiver]]['kind']=='Ttexture' else 5612
        if method=='texture_material':return self.tags[self.lease[receiver]]['material']
        if method=='set_texture_material':self.tags[self.lease[receiver]]['material']=args[1];self.lease.clear();return None
        if method in ('first_tag','next_tag'):
            if method=='first_tag':keys=[key for key,value in self.tags.items() if value['owner']==receiver];i=0
            else:
                owner=self.tags[self.lease[receiver]]['owner'];keys=[key for key,value in self.tags.items() if value['owner']==owner];i=keys.index(self.lease[receiver])+1
            if i>=len(keys):return None
            key=self.new('lease');self.lease[key]=keys[i];return key
        if method=='alloc_track':
            key=self.new('d');self.pending[key]=dict(owner=receiver,path=args[0],keys=[]);return key
        if method=='insert_track':
            key=self.new('track');self.tracks[key]=self.pending.pop(args[0]);self.lease[key]=key;return key
        if method=='track_description':return 'rotation.z'
        if method=='first_track':
            key=next(key for key,value in self.tracks.items() if value['owner']==receiver)
            lease=self.new('lease');self.lease[lease]=key;return lease
        if method=='track_add_key':
            self.tracks[self.lease[receiver]]['keys'].append((args[0],args[1]['value']));self.lease.clear();return args[1]['value']
        if method=='track_curve':
            keys=self.tracks[self.lease[receiver]]['keys'];rows=[]
            for frame,value in keys:
                at=Fraction(frame,30);rows.append(dict(time=dict(numerator=at.numerator,denominator=at.denominator),value=value,interpolation='LINEAR'))
            if self.bad_keys:rows[0]['value']+=1
            return dict(count=len(keys),keys=rows)
        if method=='curve_value':
            keys=self.tracks[self.lease[receiver]]['keys'];frame=args[0]*30
            for (a,x),(b,y) in zip(keys,keys[1:]):
                if a<=frame<=b:return x+(y-x)*(frame-a)/(b-a)+(1 if self.bad_curve else 0)
        raise AssertionError(method)

class BellTests(unittest.TestCase):
    def test_shell_is_closed_oriented_manifold_wall_with_open_cavity(self):
        points,faces=bell.shell();n=len(points)//3
        self.assertEqual(n,768);self.assertEqual(len(faces)//4,n)
        vertices=[tuple(points[i:i+3]) for i in range(0,len(points),3)]
        self.assertTrue(all(math.isfinite(x) for x in points))
        self.assertGreater(min(math.hypot(x,z) for x,y,z in vertices),0.)
        edges=Counter()
        for i in range(0,len(faces),4):
            quad=faces[i:i+4];self.assertEqual(len(set(quad)),4)
            for a,b in zip(quad,quad[1:]+quad[:1]):edges[a,b]+=1
        self.assertTrue(all(count==1 and edges[b,a]==1 for (a,b),count in edges.items()))
        # The profile creates annular wall thickness at the mouth, no disk
        # spanning the cavity. The first outer wall normal points outward.
        self.assertEqual(bell.PROFILE[7][1],bell.PROFILE[8][1])
        self.assertGreater(bell.PROFILE[7][0],bell.PROFILE[8][0])
        a,b,c=(vertices[j] for j in faces[:3]);u=[b[i]-a[i] for i in range(3)];v=[c[i]-a[i] for i in range(3)]
        self.assertGreater(u[1]*v[2]-u[2]*v[1],0.)
    def test_complete_bell_uses_native_mesh_and_independent_curve_reads(self):
        fixture=BellFixture();report=asyncio.run(bell.exercise(fixture,'document'))
        self.assertTrue(report['curve_evaluation_verified']);self.assertEqual(report['keys'],18)
        self.assertFalse(report['timeline_playback_verified']);self.assertEqual(len(fixture.tracks),2)
        self.assertEqual(len([v for v in fixture.tags.values() if v['kind']=='Ttexture']),4)
    def test_first_frame_is_required_before_any_allocation(self):
        fixture=BellFixture();fixture.time=1.
        with self.assertRaisesRegex(RuntimeError,'first frame'):asyncio.run(bell.exercise(fixture,'document'))
        self.assertFalse(fixture.nodes);self.assertFalse(fixture.pending)
    def test_bad_mesh_keys_and_curve_values_fail(self):
        for flag in ('bad_mesh','bad_curve','bad_keys'):
            fixture=BellFixture();setattr(fixture,flag,True)
            with self.assertRaises(RuntimeError):asyncio.run(bell.exercise(fixture,'document'))
