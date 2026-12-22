"""Desktop rig envelope and evaluated-preview phase guards; no SDK execution."""
import unittest
from types import SimpleNamespace
from capability_registry.desktop import rows
from host.cinema4d import desktop_mcp as desktop
from host.cinema4d.native_wire import encode_request


class DesktopRigPolicyTests(unittest.TestCase):
    def test_scoped_guarded_tag_schema_and_preview_freeze(self):
        from jsonschema import Draft202012Validator
        from host.cinema4d.native_wire import ResourceArgument
        calls=[];worker=SimpleNamespace(namespace='b'*32,sequence=0)
        def exchange(ident,receiver,values):
            encode_request(1,ident,receiver,values);calls.append(values)
            return 'verified',[] if rows_by_id[ident]['method']=='set_time' else [True]
        worker.exchange_contextual=exchange;bindings=desktop.DesktopBindings(worker);rows_by_id=bindings.rows
        ids={r['method']:r['id'] for r in bindings.rows.values()};tag=worker.namespace+':t536870913';doc=worker.namespace+':document'
        call=dict(receiver_id=tag,arguments=['13000:133:0',dict(kind='constraint_link_edit',value=dict(before=None,after=worker.namespace+':e1')),0])
        Draft202012Validator(bindings.rows[ids['parameter_set']]['input_schema']).validate(call)
        bindings.invoke(ids['parameter_set'],call);self.assertEqual(calls[-1],['13000:133:0',None,0,ResourceArgument(1)])
        scalar=dict(receiver_id=tag,arguments=['14000:400006:0',dict(kind='tag_parameter_edit',value=dict(before=dict(kind='bool',value=False),after=dict(kind='bool',value=True))),0])
        bindings.invoke(ids['parameter_set'],scalar);self.assertEqual(calls[-1],['14000:400006:0',False,0,True])
        prior=[dict(target=worker.namespace+':e1',weight=.25,flags=[True]),dict(target=worker.namespace+':e2',weight=.75,flags=[False])]
        reorder=dict(receiver_id=tag,arguments=['13000:133:0',dict(kind='constraint_reorder',value=dict(before=prior,order=[1,0])),0])
        Draft202012Validator(bindings.rows[ids['parameter_set']]['input_schema']).validate(reorder);bindings.invoke(ids['parameter_set'],reorder)
        message=dict(receiver_id=tag,arguments=['MSG_DESCRIPTION_COMMAND',dict(action='constraint_delete_target',path='12001:8:0',before=prior,index=0)])
        Draft202012Validator(bindings.rows[ids['cache_message']]['input_schema']).validate(message);bindings.invoke(ids['cache_message'],message)
        self.assertEqual(calls[-1][2],3);self.assertFalse(bindings.cache_changed)
        message['arguments'][1]['before']=[prior[0],dict(prior[1],target=None),prior[0]]
        Draft202012Validator(bindings.rows[ids['cache_message']]['input_schema']).validate(message)
        bindings.invoke(ids['cache_message'],message)
        self.assertEqual(calls[-1][3].ids,(1,1))
        self.assertEqual(calls[-1][4].values,(0,1,-2,1))
        for method,args in (('cache_message',['MSG_DESCRIPTION_COMMAND','12000:8:0']),('alloc_tag',['Tunknown']),('alloc_tag',['Trigidbody'])):
            with self.assertRaises(ValueError):bindings.prepare(ids[method],dict(receiver_id=doc if method=='alloc_tag' else tag,arguments=args))
        cache=dict(receiver_id=worker.namespace+':e1',arguments=[0,6])
        with self.assertRaises(ValueError):bindings.prepare(ids['deform_cache_points'],cache)
        bindings.invoke(ids['set_time'],dict(receiver_id=doc,arguments=[0.]));self.assertTrue(bindings.previewed)
        bindings.prepare(ids['deform_cache_points'],cache)
        with self.assertRaises(ValueError):bindings.prepare(ids['set_bind_pose'],dict(receiver_id=tag,arguments=[False]))
        for method,args,receiver in (('save_copy',[],doc),('set_pos',[[1.,0.,0.]],worker.namespace+':e1'),('parameter_set',call['arguments'],tag)):
            with self.assertRaises(ValueError):bindings.prepare(ids[method],dict(receiver_id=receiver,arguments=args))
        bindings.prepare(ids['get_time'],dict(receiver_id=doc,arguments=[]));bindings.prepare(ids['set_time'],dict(receiver_id=doc,arguments=[.4]))
        with self.assertRaises(ValueError):bindings.prepare(ids['set_time'],dict(receiver_id=doc,arguments=[241.]))

