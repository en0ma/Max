"""Assigned-target deletion schema/wire checks; no licensed SDK execution."""
from types import SimpleNamespace
import unittest
from host.cinema4d.external_session import ExternalSession
from host.cinema4d.native_wire import encode_request


class TargetDeleteWireTests(unittest.TestCase):
    def test_assigned_target_deletion_wire_and_prior_validation(self):
        from host.cinema4d.native_wire import ResourceArrayArgument,IndexBufferArgument,RealBufferArgument
        calls=[];worker=SimpleNamespace(namespace='b'*32,sequence=0)
        def exchange(ident,receiver,args):
            encode_request(1,ident,receiver,args);calls.append(args);return 'verified',[True]
        worker.exchange_contextual=exchange;session=ExternalSession(worker)
        ident=next(i for i,r in session.rows.items() if r['method']=='cache_message')
        before=[dict(target=worker.namespace+':e1',weight=.25,flags=[True,False]),dict(target=worker.namespace+':e2',weight=.75,flags=[False,True])]
        def request(prior=before,index=0,receiver=None,**extra):
            return dict(receiver_id=receiver or worker.namespace+':t536870913',arguments=['MSG_DESCRIPTION_COMMAND',
                dict(action='constraint_delete_target',path='123:8:0',before=prior,index=index,**extra)])
        session.invoke(ident,request())
        self.assertFalse(session.cache_changed)
        self.assertEqual(calls[-1],['MSG_DESCRIPTION_COMMAND','123:8:0',3,ResourceArrayArgument((1,2)),
                                  IndexBufferArgument((0,2,2)),RealBufferArgument((.25,1.,0.,.75,0.,1.))])
        from jsonschema import Draft202012Validator
        schema=Draft202012Validator(session.rows[ident]['input_schema'])
        empty=dict(target=None,weight=1.,flags=[])
        for prior,ids,counts in (([before[0],empty,before[0]],(1,1),(1,2,-1,2)),
                                 ([empty,dict(empty,flags=[True])],(),(1,-1,-2)),
                                 ([before[0]]*2,(1,1),(1,2,2))):
            args=request(prior,index=1)
            schema.validate(args)
            session.invoke(ident,args)
            self.assertEqual(calls[-1][3:5],[ResourceArrayArgument(ids),IndexBufferArgument(counts)])
        for bad in (request(index=-1),request(index=2),request(index=True),request(prior=before[:1]),request(prior=before*9),
                    request(prior=[empty,dict(empty,target=False)]),request(prior=[before[0],{**before[1],'target':'a'*32+':e2'}]),
                    request(prior=[before[0],{**before[1],'weight':float('nan')}]),request(prior=[before[0],{**before[1],'flags':[0]}]),
                    request(receiver=worker.namespace+':e1'),request(unreviewed=True)):
            with self.assertRaises(ValueError):session.prepare(ident,bad)
        session.evaluated=True
        with self.assertRaises(ValueError):session.prepare(ident,request())

    def test_typed_group_fields_preserve_identity_and_wire_order(self):
        from jsonschema import Draft202012Validator
        from host.cinema4d.native_wire import RealBufferArgument
        calls=[]
        worker=SimpleNamespace(namespace='b'*32,sequence=0)
        def exchange(ident,receiver,args):
            encode_request(1,ident,receiver,args)
            calls.append(args)
            return 'verified',[True]
        worker.exchange_contextual=exchange
        session=ExternalSession(worker)
        ids={r['method']:i for i,r in session.rows.items()}
        def request(fields,delete):
            prior=[dict(target=worker.namespace+':e1',weight=.25,flags=[True],fields=fields),
                   dict(target=worker.namespace+':e2',weight=.75,flags=[False],
                        fields=[dict(path='41:15:0',kind='int32',value=3),dict(path='42:23:0',kind='vector',value=[0,0,0])])]
            args=['MSG_DESCRIPTION_COMMAND',dict(action='constraint_delete_target',path='123:8:0',before=prior,index=1)] if delete else [
                '12:133:0',dict(kind='constraint_reorder',value=dict(before=prior,order=[1,0])),0]
            return dict(receiver_id=worker.namespace+':t536870913',arguments=args)
        number=dict(path='21:15:0',kind='int32',value=-42)
        vector=dict(path='22:23:0',kind='vector',value=[1.,-2.,3.])
        for delete in (False,True):
            ident=ids['cache_message' if delete else 'parameter_set']
            args=request([number,vector],delete)
            Draft202012Validator(session.rows[ident]['input_schema']).validate(args)
            session.invoke(ident,args)
            self.assertEqual(calls[-1][-1],RealBufferArgument((-1.,1.,2.,.25,1.,21.,15.,0.,-42.,22.,23.,0.,1.,-2.,3.,
                                                                1.,2.,.75,0.,41.,15.,0.,3.,42.,23.,0.,0.,0.,0.)))
            for bad in ([number,number],[number]*9,[dict(number,value=True)],[dict(number,path='21:23:0')],
                        [dict(number,path='2147483648:15:0')],[dict(vector,value=[0.,1.,float('nan')])],
                        [dict(vector,kind='opaque')],[dict(vector,path='22:23:0/1:19:0')],None):
                with self.assertRaises(ValueError):session.prepare(ident,request(bad,delete))
