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
        for bad in (request(index=-1),request(index=2),request(index=True),request(prior=before[:1]),request(prior=before*9),
                    request(prior=[before[0]]*2),request(prior=[before[0],{**before[1],'target':'a'*32+':e2'}]),
                    request(prior=[before[0],{**before[1],'weight':float('nan')}]),request(prior=[before[0],{**before[1],'flags':[0]}]),
                    request(receiver=worker.namespace+':e1'),request(unreviewed=True)):
            with self.assertRaises(ValueError):session.prepare(ident,bad)
        session.evaluated=True
        with self.assertRaises(ValueError):session.prepare(ident,request())
